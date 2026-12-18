"""Short private prefetch trial; restore the integrated V21 pair automatically."""
import argparse,hashlib,json,os,re,shlex,struct,subprocess,tempfile,time,zlib
from pathlib import Path
from monitor.v21.q_support.board_owner import board_owner
from monitor.v21.q_support.board import Board
from monitor.v21.q_support.recovery import RecoveryBackend

def acquisition_fault(log):
    for encoded in reversed(re.findall(r'Batch2 rejected frame \(hex\): ([0-9a-f]+)', log)):
        if len(encoded) != 2 * 992:
            continue
        frame = bytes.fromhex(encoded)
        if (int.from_bytes(frame[6:8], 'little') not in (17, 20)
                or zlib.crc32(frame[:-4]) != int.from_bytes(frame[-4:], 'little')):
            continue
        rate, index, dropped, fatal, samples, bits, channels, ticks, _, _ = struct.unpack_from(
            '<IIIIHBBIII', frame, 48
        )
        if fatal:
            peak, pair, before, after, reason = struct.unpack_from('<IIIII', frame, 92)
            result = dict(rate=rate,index=index,dropped=dropped,fatal=fatal,bits=bits,
                          channels=channels,ticks=ticks,queue_peak=peak,reason=reason)
            # The first capture emitted the gap flag without the stage code.
            if reason in (0x1000, 0x1003, 0x3003) and bits == 16 and channels == 2:
                result['timestamp_gap'] = dict(pair_in_node=pair, previous_tick=before,
                                               current_tick=after, delta_ticks=(after-before)&0xffffffff)
            if reason == 0x3003 and bits == 16 and channels == 2 and len(frame) >= 116:
                dma = struct.unpack_from('<I',frame,112)[0]
                result['dma_remaining_source_bytes'] = dict(adc=dma >> 16, timestamp=dma & 0xffff)
                if not samples and len(frame) == 992:
                    count = min(64, struct.unpack_from('<I',frame,116)[0])
                    result['dma_polls'] = [
                        dict(zip(('tick','adc_bytes','timestamp_bytes'),
                                 struct.unpack_from('<III',frame,120+12*i)))
                        for i in range(count)]
            return result
    return None


def main():
 parser=argparse.ArgumentParser(description=__doc__)
 parser.add_argument('--build',type=Path,required=True)
 parser.add_argument('--output',type=Path,required=True)
 parser.add_argument('--hold-seconds',type=int,default=6,choices=range(1,121))
 parser.add_argument('--all-audio',action='store_true')
 parser.add_argument('--scan-us',action='store_true')
 parser.add_argument('--us', action='store_true', help='Enable US without starting a Scan.')
 parser.add_argument('--restart-a0',action='store_true')
 parser.add_argument('--restart-a0-count',type=int,choices=range(1,6),default=1)
 parser.add_argument('--keep-visible',action='store_true')
 parser.add_argument('--spectre-size',type=int,choices=(8192,16384,32768,65536))
 parser.add_argument('--fft-view', choices=('Spectre', 'Radio'), default='Spectre')
 parser.add_argument('--bits',type=int,default=8)
 dual_campaign=parser.add_mutually_exclusive_group()
 dual_campaign.add_argument('--dual-adc16',action='store_true',
                            help='Compare stable and failing ADC16 rates on the diagnostic build.')
 dual_campaign.add_argument('--dual-adc16-ladder',action='store_true',
                            help='Screen each ADC16 timer period down to the first failed flow.')
 dual_campaign.add_argument('--dual-upper',action='store_true',
                            help='Screen the upper dual rates at 10, 12 and 14 bits.')
 dual_campaign.add_argument('--dual-a0',action='store_true',
                            help='Test the upper 8 through 14 bit dual rates with RADIO/A0.')
 dual_campaign.add_argument('--dual-radio',action='store_true',
                            help='Test a single dual rate with RADIO/A0.')
 dual_campaign.add_argument('--dual-screen',action='store_true',
                     help='Screen 10, 12, 14 and 16 bits on a single private load.')
 parser.add_argument('--rate',type=int)
 parser.add_argument('--frequency-khz',type=float,default=710)
 parser.add_argument('--radio-bandwidth',type=int,choices=(6000,8000,10000,12000,15000,17000,20000),default=12000)
 parser.add_argument('--audio-rate',type=int,choices=(20000,40000),default=40000)
 args=parser.parse_args();output=args.output
 if output.exists():raise FileExistsError(output)
 binary=args.build/'sketch.ino.bin';sha=hashlib.sha256(binary.read_bytes()).hexdigest()
 b=Board(json.loads(Path('arduino/v21/unoq.json').read_text()))
 metadata=json.loads((args.build/'build.json').read_text())
 if sha!=metadata['firmware_sha256']:raise RuntimeError('Build binary differs')
 adc16_campaign=args.dual_adc16 or args.dual_adc16_ladder
 grouped_dual=args.dual_screen or args.dual_upper or args.dual_a0 or adc16_campaign
 dual_audio=args.dual_a0 or args.dual_radio
 if (grouped_dual or dual_audio) and not metadata.get('dual_rates'):
  parser.error('Dual campaign requires a --dual-rates build')
 if args.dual_radio and args.rate is None:
  parser.error('--dual-radio requires --rate')
 cases=[(args.bits,args.rate,output)]
 if grouped_dual:
  if args.dual_adc16_ladder:
   from experiments.v21.node_prefetch.dual_stage import ADC16_PERIODS
   ladder=tuple((16,ticks) for ticks in ADC16_PERIODS[1:])
  elif args.dual_adc16:
   ladder=((16,2099),(16,2090))
  elif args.dual_upper:
   ladder=((10,250),(12,296),(14,368))
  elif args.dual_a0:
   ladder=((8,200),(10,250),(12,296),(14,368))
  else:
   ladder=((10,272),(12,320),(14,392),(16,2090))
  cases=[(bits,160000000//ticks,output.with_name(
      f'{output.stem}-{ticks}ticks.json' if adc16_campaign else f'{output.stem}-{bits}bit.json'))
         for bits,ticks in ladder]
  for _,_,case_output in cases:
   if case_output.exists():raise FileExistsError(case_output)
 sources=args.build/'candidate_sources'
 for name,digest in metadata['sources'].items():
  if hashlib.sha256((sources/name).read_bytes()).hexdigest()!=digest:raise RuntimeError('Candidate source differs: '+name)
 report={'performance_acceptance_eligible':metadata['performance_acceptance_eligible'],
         'counter_semantics':metadata['counter_semantics']}
 with tempfile.TemporaryDirectory() as tmp:
  with board_owner(b.serial,'Prepare private prefetch candidate'):
   backend=RecoveryBackend(b.serial);baseline=backend.preflight()
   if baseline['identity']!=metadata['baseline']:raise RuntimeError('Build baseline no longer installed')
   folder=b.shell('mktemp','-d','/tmp/v21-prefetch.XXXXXXXX',capture=True).stdout.strip()
   binding=dict(baseline['identity'],firmware_sha256=sha,relay_sha256=metadata.get('relay_sha256',baseline['identity']['relay_sha256']))
   binding_path=Path(tmp)/'binding.json';binding_path.write_text(json.dumps(binding))
   b.run('push',str(binary),folder+'/candidate.bin',capture=True)
   if metadata.get('dual_rates') or metadata.get('rate2424') or metadata.get('relay_only') or metadata.get('new_high'):
    relay=args.build/'relay.bin'
    if hashlib.sha256(relay.read_bytes()).hexdigest()!=metadata['relay_sha256']:raise RuntimeError('Candidate relay differs')
    b.run('push',str(relay),folder+'/candidate.relay',capture=True)
   loader=Path('experiments/v21/queue40/load_private.py').read_text()
   old="'acquisition_storage.h')"
   if loader.count(old)!=2:raise RuntimeError('Private loader header list changed')
   loader=loader.replace(old,"'acquisition_storage.h', 'acquisition.h', 'node_leases.h', 'native_profiles.h', 'generator_dma.h')")
   if metadata.get('dual_rates') or args.all_audio or args.scan_us or args.restart_a0 or args.hold_seconds>12:
    timeout=max(90,args.hold_seconds+50+args.restart_a0_count*8)
    if grouped_dual:timeout=max(timeout,len(cases)*(args.hold_seconds+28)+15)
    loader=loader.replace('deadline = time.monotonic() + 45',f'deadline = time.monotonic() + {timeout}')
   p=Path(tmp)/'load.py';p.write_text(loader)
   b.run('push',str(p),folder+'/load.py',capture=True)
   if not (sources/'sketch.ino').is_file():
    # A header-only candidate keeps the verified installed sketch entry point.
    original=b.local/'sketch/sketch.ino'
    expected=backend.sha(baseline['app_root']+'/sketch/sketch.ino')
    if hashlib.sha256(original.read_bytes()).hexdigest()!=expected:
     raise RuntimeError('Installed sketch entry point differs from local source')
    b.run('push',str(original),folder+'/candidate.ino',capture=True)
   for source in sources.iterdir():
    remote_name='candidate.ino' if source.name=='sketch.ino' else 'candidate.'+source.name
    b.run('push',str(source),folder+'/'+remote_name,capture=True)
   command=shlex.join(['python3',folder+'/load.py',folder,baseline['identity']['firmware_sha256'],sha])
   b.shell('sh','-c',f'nohup {command} >{folder}/job.log 2>&1 </dev/null &')
  def wait(phases):
   deadline=time.monotonic()+300
   while time.monotonic()<deadline:
    raw=b.shell('sh','-c',f'cat {folder}/status.json 2>/dev/null || true',capture=True).stdout
    if raw and json.loads(raw)['phase'] in phases:return json.loads(raw)['phase']
    time.sleep(2)
   raise RuntimeError('Loader state pending: '+folder)
  failure=None
  try:
   if wait({'ready','restoring','restored'})!='ready':raise RuntimeError('Candidate never ready')
   if metadata.get('acquisition_diagnostic'):
    log_since=b.shell('date','-u','+%Y-%m-%dT%H:%M:%SZ',capture=True).stdout.strip()
   env=dict(os.environ,V21_PRIVATE_PAIR=str(binding_path))
   if metadata.get('new_high') or metadata.get('dual_rates'):env['V21_CANDIDATE_BUILD']=str(args.build)
   if metadata.get('dual_rates'):env.update(V21_DUAL_RATES='1',V21_CANDIDATE_QUEUE='16')
   if metadata.get('queue16_high'):env['V21_CANDIDATE_QUEUE']='16'
   if metadata.get('extreme8'):env['V21_CANDIDATE_QUEUE']='40'
   extra=['--wav','--fm','--voices','1','--synth-profile','sustained-fm'] if args.all_audio else []
   if args.scan_us:extra+=['--scan-during-a0']
   if args.scan_us or args.us:extra+=['--us']
   if args.restart_a0:extra+=['--restart-a0','--restart-a0-count',str(args.restart_a0_count)]
   if args.keep_visible:extra+=['--keep-visible']
   view=['--analysis-mode','fft','--radio-with-analysis','--fft-view',args.fft_view,'--fft-size',str(args.spectre_size)] if args.spectre_size else ['--radio-time-view']
   probe='tools/v21_high_bits_probe.py' if metadata.get('dual_rates') or metadata.get('high_bits') or metadata.get('new_high') else 'tools/v21_private_radio_probe.py'
   playback=['--hold-radio-seconds',str(args.hold_seconds),'--no-retune',*view,*extra]
   if metadata.get('dual_rates'):
    playback=['--analysis-mode','vt','--time-channels','CH1+CH2']
    if args.keep_visible:playback+=['--keep-visible']
    if dual_audio:
     playback+=['--radio-with-analysis','--hold-radio-seconds',str(args.hold_seconds),'--no-retune']
   codes=[]
   for bits,rate,case_output in cases:
    code=subprocess.run([os.sys.executable,probe,'--serial',b.serial,
        '--output',str(case_output),'--bits',str(bits),'--rate',str(rate or (2424242 if metadata.get('rate2424') else 2388059)),'--frequency-khz',str(args.frequency_khz),
        '--audio-rate',str(args.audio_rate),'--radio-bandwidth',str(args.radio_bandwidth),'--duration',str(args.hold_seconds+(40 if args.scan_us else 26 if args.all_audio or dual_audio else 12)),
        *playback],env=env).returncode
    codes.append(dict(bits=bits,rate=rate,output=str(case_output),returncode=code))
    if code:
     if not grouped_dual or not case_output.is_file():break
     observation=json.loads(case_output.read_text())
     if not (observation.get('worker_released') and
             observation.get('shutdown_status',[False])[0] and
             observation.get('errors')==['Assertion failed: analysis_has_data']):break
   report.update(gui_returncode=next((case['returncode'] for case in codes if case['returncode']),0),
                 identity=binding,remote=folder,cases=codes)
   if metadata.get('acquisition_diagnostic'):
    log_command=shlex.join(['docker','logs','--since',log_since,'--tail','80','serialmonitor-usb-stream-v21'])
    log=b.shell('sh','-c',log_command+' 2>&1',capture=True).stdout
    report['acquisition_fault']=acquisition_fault(log)
  except Exception as error:
   failure=error
   report['error']=repr(error)
  finally:
   b.shell('touch',folder+'/stop');report['restored']=wait({'restored'})=='restored'
   # The generic observer assumes legacy field108 semantics. Preserve raw
   # intervals but suppress its derived margin/qualification for this candidate.
   for _,_,case_output in cases:
    wire_path=case_output.with_suffix('.wire.json')
    if wire_path.exists() and not metadata['performance_acceptance_eligible']:
     wire=json.loads(wire_path.read_text())
     wire.update(performance_acceptance_eligible=False,
                 node_timing_note=metadata['counter_semantics'])
     for phase in [wire.get('all',{}),wire.get('radio_playing',{}),*wire.get('phases',{}).values()]:
      if isinstance(phase,dict):
       phase['headroom_pass']=False
       phase['mean_send_margin']=None
     wire_path.write_text(json.dumps(wire,indent=2)+'\n')
  with board_owner(b.serial,'Verify prefetch trial restoration'):
   report['safe_profile']=backend.safe_profile(backend.preflight()['identity'])['recovery']
   b.shell('rm','-rf',folder)
  output.with_suffix('.trial.json').write_text(json.dumps(report,indent=2)+'\n')
  print(json.dumps(report),flush=True)
  if failure is not None:raise failure
 if metadata.get('dual_rates') and report['gui_returncode']:
  raise SystemExit(report['gui_returncode'])
if __name__=='__main__':main()

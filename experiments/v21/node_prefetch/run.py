"""Short private prefetch trial; restore the integrated V21 pair automatically."""
import argparse,hashlib,json,os,re,shlex,struct,subprocess,tempfile,time
from pathlib import Path
from monitor.v21.q_support.board_owner import board_owner
from monitor.v21.q_support.board import Board
from monitor.v21.q_support.recovery import RecoveryBackend

def acquisition_fault(log):
    for encoded in reversed(re.findall(r'Batch2 rejected frame \(hex\): ([0-9a-f]+)', log)):
        frame = bytes.fromhex(encoded)
        if len(frame) < 112 or int.from_bytes(frame[6:8], 'little') not in (17, 20):
            continue
        rate, index, dropped, fatal, _, bits, channels, ticks, _, _ = struct.unpack_from(
            '<IIIIHBBIII', frame, 48
        )
        if fatal:
            return dict(rate=rate,index=index,dropped=dropped,fatal=fatal,bits=bits,
                        channels=channels,ticks=ticks,queue_peak=struct.unpack_from('<I',frame,92)[0],
                        reason=struct.unpack_from('<I',frame,108)[0])
    return None


def main():
 parser=argparse.ArgumentParser(description=__doc__)
 parser.add_argument('--build',type=Path,required=True)
 parser.add_argument('--output',type=Path,required=True)
 parser.add_argument('--hold-seconds',type=int,default=6,choices=range(1,61))
 parser.add_argument('--all-audio',action='store_true')
 parser.add_argument('--scan-us',action='store_true')
 parser.add_argument('--restart-a0',action='store_true')
 parser.add_argument('--restart-a0-count',type=int,choices=range(1,6),default=1)
 parser.add_argument('--keep-visible',action='store_true')
 parser.add_argument('--spectre-size',type=int,choices=(8192,16384,32768,65536))
 parser.add_argument('--bits',type=int,default=8)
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
   if metadata.get('rate2424') or metadata.get('relay_only') or metadata.get('new_high'):
    relay=args.build/'relay.bin'
    if hashlib.sha256(relay.read_bytes()).hexdigest()!=metadata['relay_sha256']:raise RuntimeError('Candidate relay differs')
    b.run('push',str(relay),folder+'/candidate.relay',capture=True)
   loader=Path('experiments/v21/queue40/load_private.py').read_text()
   old="'acquisition_storage.h')"
   if loader.count(old)!=2:raise RuntimeError('Private loader header list changed')
   loader=loader.replace(old,"'acquisition_storage.h', 'acquisition.h', 'node_leases.h', 'native_profiles.h')")
   if args.all_audio or args.scan_us or args.restart_a0 or args.hold_seconds>12:
    timeout=max(90,args.hold_seconds+50+args.restart_a0_count*8)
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
   if metadata.get('new_high'):env['V21_CANDIDATE_BUILD']=str(args.build)
   if metadata.get('queue16_high'):env['V21_CANDIDATE_QUEUE']='16'
   if metadata.get('extreme8'):env['V21_CANDIDATE_QUEUE']='40'
   extra=['--wav','--fm','--voices','1','--synth-profile','sustained-fm'] if args.all_audio else []
   if args.scan_us:extra+=['--scan-during-a0','--us']
   if args.restart_a0:extra+=['--restart-a0','--restart-a0-count',str(args.restart_a0_count)]
   if args.keep_visible:extra+=['--keep-visible']
   view=['--analysis-mode','fft','--radio-with-analysis','--fft-view','Spectre','--fft-size',str(args.spectre_size)] if args.spectre_size else ['--radio-time-view']
   probe='tools/v21_high_bits_probe.py' if metadata.get('high_bits') or metadata.get('new_high') else 'tools/v21_private_radio_probe.py'
   code=subprocess.run([os.sys.executable,probe,'--serial',b.serial,
       '--output',str(output),'--bits',str(args.bits),'--rate',str(args.rate or (2424242 if metadata.get('rate2424') else 2388059)),'--frequency-khz',str(args.frequency_khz),
       '--audio-rate',str(args.audio_rate),'--radio-bandwidth',str(args.radio_bandwidth),'--duration',str(args.hold_seconds+(40 if args.scan_us else 26 if args.all_audio else 12)),
       '--hold-radio-seconds',str(args.hold_seconds),'--no-retune',*view,*extra],env=env).returncode
   report.update(gui_returncode=code,identity=binding,remote=folder)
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
   wire_path=output.with_suffix('.wire.json')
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
if __name__=='__main__':main()

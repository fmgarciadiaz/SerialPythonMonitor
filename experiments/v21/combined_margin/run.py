import hashlib,json,os,shlex,subprocess,time,tempfile
from pathlib import Path
from monitor.v21.q_support.board_owner import board_owner
from monitor.v21.q_support.board import Board
from monitor.v21.q_support.recovery import RecoveryBackend,recover
from experiments.v21.combined_margin.stage import candidate
b=Board(json.loads(Path('arduino/v21/unoq.json').read_text()))
import argparse
parser=argparse.ArgumentParser(description='Private combined V21 trial; requires matching prebuilt queue40 firmware and relay.')
parser.add_argument('--audio-rate',type=int,choices=(20000,40000),default=20000)
parser.add_argument('--build',type=Path,default=Path('/private/tmp/v21_combined_margin_build'))
parser.add_argument('--output',type=Path)
parser.add_argument('--pcm12',action='store_true')
parser.add_argument('--index',action='store_true')
parser.add_argument('--hold-seconds',type=int,choices=(6,12,20),default=6)
args=parser.parse_args()
if args.pcm12:
 from experiments.v21.combined_pcm12.stage import candidate
if args.index:
 if not args.pcm12:parser.error('--index requires --pcm12')
 from experiments.v21.combined_pcm12_index.stage import candidate
index=args.index
rate=args.audio_rate
hold=args.hold_seconds
pcm12=args.pcm12
output=args.output or Path(f'diagnosticos/resultados_v21/combined_radio{rate//1000}.json')
if output.exists():raise FileExistsError(output)
report={}
with tempfile.TemporaryDirectory() as tmp:
 with board_owner(b.serial,'Prepare combined V21 private pair'):
  backend=RecoveryBackend(b.serial);baseline=backend.preflight()
  folder=b.shell('mktemp','-d','/tmp/v21-combined.XXXXXXXX',capture=True).stdout.strip()
  binary=args.build/'sketch.ino.bin'
  expected=hashlib.sha256(binary.read_bytes()).hexdigest()
  relaybin=binary.with_name('relay.bin')
  binding=dict(baseline['identity'],firmware_sha256=expected,relay_sha256=hashlib.sha256(relaybin.read_bytes()).hexdigest())
  bind=Path(tmp)/'binding.json';bind.write_text(json.dumps(binding))
  b.run('push',str(binary),folder+'/candidate.bin',capture=True)
  b.run('push',str(relaybin),folder+'/candidate.relay',capture=True)
  b.run('push','experiments/v21/queue40/load_private.py',folder+'/load.py',capture=True)
  original={p.name:p.read_bytes() for p in (b.local/'sketch').iterdir() if p.is_file()}
  changed,_=candidate(original,{p.name:p.read_bytes() for p in Path('arduino/v21/relay').iterdir() if p.is_file()})
  b.run('push',str(b.local/'sketch/sketch.ino'),folder+'/candidate.ino',capture=True)
  for name,data in changed.items():
   if original.get(name)==data:continue
   p=Path(tmp)/name;p.write_bytes(data);b.run('push',str(p),folder+'/candidate.'+name,capture=True)
  cmd=shlex.join(['python3',folder+'/load.py',folder,baseline['identity']['firmware_sha256'],expected])
  b.shell('sh','-c',f'nohup {cmd} >{folder}/job.log 2>&1 </dev/null &')
 def wait(phases):
  deadline=time.monotonic()+125
  while time.monotonic()<deadline:
   status=b.shell('sh','-c',f'cat {folder}/status.json 2>/dev/null || true',capture=True).stdout
   if status and json.loads(status)['phase'] in phases:return json.loads(status)['phase']
   time.sleep(1)
  raise RuntimeError('Private loader status timeout: '+folder)
 try:
  if wait({'ready','restoring','restored'})!='ready':raise RuntimeError('Candidate not ready')
  env=dict(os.environ,V21_COMBINED_BINDING=str(bind),V21_COMBINED_PCM12='1' if pcm12 else '0')
  args=[os.sys.executable,'tools/v21_combined_radio_probe.py','--serial',b.serial,'--output',str(output),'--bits','8','--rate','2388059','--frequency-khz','710','--audio-rate',str(rate),'--duration',str(hold+12),'--hold-radio-seconds',str(hold),'--radio-time-view','--no-retune']
  completed=subprocess.run(args,env=env)
  report.update(gui_returncode=completed.returncode,identity=binding,remote=folder,pcm12=pcm12,index=index)
 finally:
  b.shell('touch',folder+'/stop')
  report['restored']=wait({'restored'})=='restored'
 with board_owner(b.serial,'Verify restored V21 combined trial'):
  verification=backend.safe_profile(backend.preflight()['identity'])
  report['safe_profile']=verification['recovery']
  b.shell('rm','-rf',folder)
 output.with_suffix('.trial.json').write_text(json.dumps(report,indent=2)+'\n')
 print(json.dumps(report),flush=True)

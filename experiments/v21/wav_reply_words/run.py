"""Run one reply-only trial and restore the integrated V21 pair automatically."""
import argparse,hashlib,json,os,shlex,subprocess,tempfile,time
from pathlib import Path
from monitor.v21.q_support.board_owner import board_owner
from monitor.v21.q_support.board import Board
from monitor.v21.q_support.recovery import RecoveryBackend
from experiments.v21.wav_reply_words.stage import candidate

def main():
 parser=argparse.ArgumentParser(description=__doc__)
 parser.add_argument('--build',type=Path,default=Path('/private/tmp/v21_wav_reply_build'))
 parser.add_argument('--output',type=Path,required=True)
 args=parser.parse_args();output=args.output
 if output.exists():raise FileExistsError(output)
 binary=args.build/'sketch.ino.bin';sha=hashlib.sha256(binary.read_bytes()).hexdigest()
 b=Board(json.loads(Path('arduino/v21/unoq.json').read_text()))
 report={}
 with tempfile.TemporaryDirectory() as tmp:
  with board_owner(b.serial,'Prepare reply-only candidate'):
   backend=RecoveryBackend(b.serial);baseline=backend.preflight()
   folder=b.shell('mktemp','-d','/tmp/v21-reply.XXXXXXXX',capture=True).stdout.strip()
   binding=dict(baseline['identity'],firmware_sha256=sha)
   binding_path=Path(tmp)/'binding.json';binding_path.write_text(json.dumps(binding))
   b.run('push',str(binary),folder+'/candidate.bin',capture=True)
   b.run('push','experiments/v21/queue40/load_private.py',folder+'/load.py',capture=True)
   b.run('push',str(b.local/'sketch/sketch.ino'),folder+'/candidate.ino',capture=True)
   original={p.name:p.read_bytes() for p in (b.local/'sketch').iterdir() if p.is_file()}
   changed=candidate(original)
   p=Path(tmp)/'wav_protocol.h';p.write_bytes(changed['wav_protocol.h'])
   b.run('push',str(p),folder+'/candidate.wav_protocol.h',capture=True)
   command=shlex.join(['python3',folder+'/load.py',folder,baseline['identity']['firmware_sha256'],sha])
   b.shell('sh','-c',f'nohup {command} >{folder}/job.log 2>&1 </dev/null &')
  def wait(phases):
   deadline=time.monotonic()+150
   while time.monotonic()<deadline:
    raw=b.shell('sh','-c',f'cat {folder}/status.json 2>/dev/null || true',capture=True).stdout
    if raw and json.loads(raw)['phase'] in phases:return json.loads(raw)['phase']
    time.sleep(2)
   raise RuntimeError('Loader state pending: '+folder)
  try:
   if wait({'ready','restoring','restored'})!='ready':raise RuntimeError('Candidate never ready')
   env=dict(os.environ,V21_PRIVATE_PAIR=str(binding_path))
   code=subprocess.run([os.sys.executable,'tools/v21_private_radio_probe.py','--serial',b.serial,
       '--output',str(output),'--bits','8','--rate','2388059','--frequency-khz','710',
       '--audio-rate','40000','--radio-bandwidth','12000','--duration','18',
       '--hold-radio-seconds','6','--radio-time-view','--no-retune'],env=env).returncode
   report.update(gui_returncode=code,identity=binding,remote=folder)
  finally:
   b.shell('touch',folder+'/stop');report['restored']=wait({'restored'})=='restored'
  with board_owner(b.serial,'Verify reply trial restoration'):
   report['safe_profile']=backend.safe_profile(backend.preflight()['identity'])['recovery']
   b.shell('rm','-rf',folder)
  output.with_suffix('.trial.json').write_text(json.dumps(report,indent=2)+'\n')
  print(json.dumps(report),flush=True)
if __name__=='__main__':main()

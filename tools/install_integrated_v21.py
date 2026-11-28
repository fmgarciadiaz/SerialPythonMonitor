"""Install the source-matched experimental V21 pair; backup and receipt required."""
import argparse,hashlib,json,shlex,sys,tempfile,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from monitor.v21.q_support.board_owner import board_owner
from monitor.v21.q_support.board import Board,source_files
from monitor.v21.q_support.recovery import RecoveryBackend
from monitor.v21.q_support.prepare import atomic_report
from monitor.v21.io.live_connection import installed_identity

def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def main():
 parser=argparse.ArgumentParser(description=__doc__)
 parser.add_argument('--build',type=Path,required=True)
 parser.add_argument('--backup',type=Path,required=True)
 parser.add_argument('--report',type=Path,required=True)
 args=parser.parse_args()
 binary=args.build/'sketch.ino.bin';relay=args.build/'relay.bin'
 hashes=json.loads((args.build/'identity.json').read_text())
 if hashes!={'sketch.ino.bin':sha(binary),'relay.bin':sha(relay)}:raise ValueError('Build hash mismatch')
 receipt=ROOT/'monitor/v21/q_support/installed_pair.json';old_receipt=receipt.read_bytes()
 backup=args.backup.resolve()
 if not backup.is_relative_to(ROOT/'respaldos/parejas'):raise ValueError('Backup must be a paired project backup')
 if not (backup/'sources.zip').is_file():raise ValueError('Paired backup missing')
 b=Board(json.loads((ROOT/'arduino/v21/unoq.json').read_text()))
 report=dict(ok=False,experimental=True)
 out=args.report
 if out.exists():raise FileExistsError(out)
 with board_owner(b.serial,'Install integrated experimental V21'),tempfile.TemporaryDirectory() as tmp:
  backend=RecoveryBackend(b.serial);baseline=backend.preflight()
  if json.loads((backup/'identity.json').read_text())!=baseline['identity']:
   raise ValueError('Backup identity does not match current pair')
  for name,key in (('sketch.ino.bin','firmware_sha256'),('relay.bin','relay_sha256')):
   if sha(backup/name)!=baseline['identity'][key]:raise ValueError('Backup binary mismatch')
  expected=dict(baseline['identity'],firmware_sha256=hashes['sketch.ino.bin'],relay_sha256=hashes['relay.bin'])
  folder=b.shell('mktemp','-d','/tmp/v21-install.XXXXXXXX',capture=True).stdout.strip()
  report.update(before=baseline['identity'],expected=expected,remote=folder,backup=str(backup.relative_to(ROOT)))
  atomic_report(out,report)
  b.run('push',str(binary),folder+'/candidate.bin',capture=True)
  if hashes['relay.bin']!=baseline['identity']['relay_sha256']:
   b.run('push',str(relay),folder+'/candidate.relay',capture=True)
  b.run('push',str(ROOT/'monitor/v21/q_support/install_job.py'),folder+'/load.py',capture=True)
  b.run('push',str(b.local/'sketch/sketch.ino'),folder+'/candidate.ino',capture=True)
  # Stage every supported header; the supervisor preserves originals/removes new ones on rollback.
  for name in ('wav_dma.h','wav.h','pcm_copy.h','current_index.h','wav_protocol.h','pcm12.h','high_rate_profile.h','acquisition_storage.h','wav_queue.h','native_profiles.h','acquisition.h','generator.h','generator_dma.h'):
   b.run('push',str(b.local/'sketch'/name),folder+'/candidate.'+name,capture=True)
  cmd=shlex.join(['python3',folder+'/load.py',folder,baseline['identity']['firmware_sha256'],expected['firmware_sha256']])
  b.shell('sh','-c',f'nohup {cmd} >{folder}/job.log 2>&1 </dev/null &')
  def phase():
   raw=b.shell('sh','-c',f'cat {folder}/status.json 2>/dev/null || true',capture=True).stdout
   return json.loads(raw)['phase'] if raw else None
  def wait(wanted):
   deadline=time.monotonic()+150
   while time.monotonic()<deadline:
    value=phase()
    if value in wanted:return value
    time.sleep(2)
   raise RuntimeError('Remote installation pending: '+folder)
  committed=False
  try:
   if wait({'ready','restoring','restored'})!='ready':raise RuntimeError('Candidate never ready')
   actual=installed_identity(b.serial,require_accepted=False)
   if actual!=expected:raise RuntimeError('Installed candidate differs')
   report['safe_profile']=backend.safe_profile(expected)
   sources={str(p.relative_to(b.local)):sha(p) for p in source_files(b.local)}
   new=dict(version=21,app=expected['app'],scope='Experimental integrated queue40/PCM12 hybrid; short real RADIO validation; no sustained headroom qualification',
       identity={k:expected[k] for k in ('firmware_sha256','relay_sha256')},sources=sources)
   atomic_report(receipt,new)
   # Full remote source and binary verification against the new concrete receipt.
   if backend.preflight()['identity']!=expected:raise RuntimeError('New receipt verification failed')
   b.shell('touch',folder+'/commit')
   if wait({'committed','restored'})!='committed':raise RuntimeError('Installation did not commit')
   committed=True
   report['ok']=True
   print('Integrated V21 pair installed and receipt verified',flush=True)
  except BaseException as exc:
   report['error']=repr(exc)
   if phase()=='committed':committed=True
   if not committed:
    b.shell('touch',folder+'/stop')
    if wait({'restored'})=='restored':
     receipt.write_bytes(old_receipt)
     report['rollback']=backend.safe_profile(baseline['identity'])
   raise
  finally:
   report['committed']=committed
   atomic_report(out,report)
   if committed or report.get('rollback'):b.shell('rm','-rf',folder)
 return 0
if __name__=='__main__':raise SystemExit(main())

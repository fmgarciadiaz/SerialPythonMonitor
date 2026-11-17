"""Install a physically tested PCM/PING/rate update into the same V20 app, with rollback.

Detached Q supervisor owns upload and restores the full old cache on failure or
missing commit. Local receipt publication occurs only after identity/snapshot proof.
"""
import argparse
from dataclasses import replace
import hashlib
import json
import os
from pathlib import Path
import shlex
import signal
import sys
import tempfile
import uuid
import zipfile
ROOT=Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:sys.path.insert(0,str(ROOT))
from monitor.v20.q_support.prepare import atomic_report
from monitor.v20.q_support.working_pair import RECEIPT,manifest,receipt_from_report
from monitor.v20.q_support.recovery import pending_path
from tools.trial_wav_current_v20 import validate_build,candidate_sources,WavTrialBackend,digest

JOB=r'''import fcntl,hashlib,json,os,pathlib,subprocess,sys,tarfile,time,zipfile
folder=pathlib.Path(sys.argv[1]);cfg=json.loads(sys.argv[2]);base=cfg['baseline'];root=pathlib.Path(base['app_root'])
errors=[];mutated=False;committed=False;owned=False

def run(*args):return subprocess.check_output(args,text=True).strip()
def sha(p):return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()
def inspect(n):return json.loads(run('docker','inspect',n))[0]
def state(phase,**kw):
 p=folder/'status.tmp';p.write_text(json.dumps(dict(pid=os.getpid(),phase=phase,state='done' if phase=='done' else 'running',**kw)));p.replace(folder/'status.json')
def bsp():
 for n,h in cfg['bsp'].items():
  if sha(n)!=h:raise RuntimeError('BSP changed')
def source_check(expected):
 excluded={'.cache','.git','__pycache__','data','.venv'}
 actual={p.relative_to(root).as_posix():sha(p) for p in root.rglob('*') if p.is_file() and not p.is_symlink() and not any(x in excluded for x in p.relative_to(root).parts) and p.name!='.DS_Store' and p.suffix!='.pyc'}
 if actual!=expected:raise RuntimeError('App sources differ')
def reload():
 run('arduino-app-cli','app','stop',str(root))
 boot=cfg['boot'];run('gpioset','-c',boot['chip'],'-t0',str(boot['reset_line'])+'=0')
 try:run('gpioset','-c',boot['chip'],'-t0',str(boot['ready_line'])+'=1')
 finally:run('gpioset','-c',boot['chip'],'-t0',str(boot['reset_line'])+'=1')
 run('arduino-app-cli','app','start',str(root),'--no-prepare');bsp()
def stop_relay():
 run('docker','stop','--time','3',base['relay']['Id'])
 if inspect(base['relay']['Id'])['State']['Running']:raise RuntimeError('Relay still running; uploader forbidden')
def start_relay(expected=None):
 if sha(base['relay_binary'])!=(expected or base['identity']['relay_sha256']):raise RuntimeError('Relay BIN changed')
 run('docker','start',base['relay']['Id'])
 run('docker','exec','--user','0:0',base['relay']['Id'],'python3','-c',"import pathlib,sys;p=pathlib.Path('/scope_cpu_governor');p.write_text(sys.argv[1]);assert p.read_text().strip()==sys.argv[1]",cfg['governor'])
 if pathlib.Path(cfg['governor_path']).read_text().strip()!=cfg['governor']:raise RuntimeError('Governor changed')
lock=open('/tmp/serialmonitor-v20-recovery.lock','a+')
try:
 fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB);owned=True
 if str(root)!='/home/arduino/ArduinoApps/scope-v20-20261031-225916':raise RuntimeError('Unexpected app path')
 state('preflight');bsp();source_check(cfg['old_sources'])
 if sha(base['firmware'])!=base['identity']['firmware_sha256']:raise RuntimeError('Baseline BIN changed')
 if sha(folder/'candidate.zip')!=cfg['archive_sha256']:raise RuntimeError('Archive changed')
 allowed={'chunk-copy':{'sketch/wav.h','sketch/wav_dma.h','sketch/pcm_copy.h'},'ping-words':{'sketch/benchmark_protocol.h','sketch/ping_words.h'},'rate-22':{'sketch/sketch.ino','sketch/native_profiles.h','sketch/high_rate_profile.h','sketch/sample_packing.h','sketch/frame_copy.h','sketch/pack8.h'}}
 variant=cfg.get('variant','chunk-copy')
 if variant not in allowed or set(cfg['changes'])!=allowed[variant]:raise RuntimeError('Unknown update scope')
 with zipfile.ZipFile(folder/'candidate.zip') as z:
  if set(z.namelist())!=set(cfg['changes']):raise RuntimeError('Unexpected source changes')
  for n in z.namelist():
   if n not in allowed[variant] or hashlib.sha256(z.read(n)).hexdigest()!=cfg['new_sources'][n]:raise RuntimeError('Invalid candidate source')
 # Bounded backup of complete cache, sources and firmware, not user app library.
 if int(run('du','-sb',str(root/'.cache')).split()[0])>250*1024*1024:raise RuntimeError('Cache too large for bounded backup')
 with tarfile.open(folder/'baseline.tar.gz','w:gz') as t:
  t.add(root/'.cache',arcname='.cache')
  for n in cfg['old_sources']:t.add(root/n,arcname=n)
 if cfg.get('paired_relay_sha256'):
  if variant!='rate-22' or sha(folder/'relay.bin')!=cfg['paired_relay_sha256']:raise RuntimeError('Paired relay changed')
  import shutil
  shutil.copyfile(base['relay_binary'],folder/'baseline_relay.bin')
  if sha(folder/'baseline_relay.bin')!=base['identity']['relay_sha256']:raise RuntimeError('Relay backup differs')
 state('backed_up',backup_sha256=sha(folder/'baseline.tar.gz'))
 mutated=True;stop_relay()
 run('arduino-app-cli','app','stop',str(root))
 with zipfile.ZipFile(folder/'candidate.zip') as z:z.extractall(root)
 source_check(cfg['new_sources']);state('upload');reload()
 if sha(base['firmware'])!=cfg['firmware_sha256']:raise RuntimeError('Recompiled candidate BIN differs')
 if cfg.get('paired_relay_sha256'):
  import shutil
  shutil.copyfile(folder/'relay.bin',base['relay_binary']);os.chmod(base['relay_binary'],0o755)
 start_relay(cfg.get('paired_relay_sha256'));state('ready',backup_sha256=sha(folder/'baseline.tar.gz'))
 began=time.monotonic()
 while not (folder/'commit').exists() and not (folder/'stop').exists() and time.monotonic()-began<120:time.sleep(.2)
 committed=(folder/'commit').exists() and not (folder/'stop').exists()
 if not committed:raise RuntimeError('No verified commit; restoring original')
except BaseException as e:errors.append(repr(e))
finally:
 if owned and mutated and not committed:
  state('rollback')
  try:
   stop_relay();run('arduino-app-cli','app','stop',str(root))
   # Restore complete cache and original source graph; remove candidate-only file.
   import shutil
   shutil.rmtree(root/'.cache')
   for n in cfg['changes']:
    if n not in cfg['old_sources']:(root/n).unlink(missing_ok=True)
   with tarfile.open(folder/'baseline.tar.gz') as t:t.extractall(root)
   if cfg.get('paired_relay_sha256'):
    shutil.copyfile(folder/'baseline_relay.bin',base['relay_binary']);os.chmod(base['relay_binary'],0o755)
   source_check(cfg['old_sources']);reload()
   if sha(base['firmware'])!=base['identity']['firmware_sha256']:raise RuntimeError('Restored BIN differs')
   start_relay()
  except BaseException as e:errors.append('rollback: '+repr(e))
 state('done',committed=committed,exit_status=0 if committed and not errors else 1,errors=errors)
 lock.close()
'''


def install(build_path,trial_path,output,serial,relay_report=None):
 from monitor.v20.board_owner import board_owner
 from monitor.v20.io.receiver_lifecycle import ReceiverLifecycle
 from monitor.v20.io.device_snapshot import DeviceIdentity
 from monitor.v20.memory_contract import load_contract
 from monitor.v20.q_support.backend import GOVERNOR
 from monitor.v20.q_support.board import Board
 from monitor.v20.io.live_connection import installed_identity
 build=validate_build(build_path,serial)
 variant=build.get('variant')
 allowed={'chunk-copy':{'sketch/wav.h','sketch/wav_dma.h','sketch/pcm_copy.h'},'ping-words':{'sketch/benchmark_protocol.h','sketch/ping_words.h'},'rate-22':{'sketch/sketch.ino','sketch/native_profiles.h','sketch/high_rate_profile.h','sketch/sample_packing.h','sketch/frame_copy.h','sketch/pack8.h'}}
 if variant not in allowed:raise ValueError('Only tested PCM/PING candidates permitted')
 trial_path=Path(trial_path).resolve();trial=json.loads(trial_path.read_text())
 if (not trial_path.is_relative_to(ROOT/'diagnosticos/resultados_v20') or trial.get('ok') is not True or trial.get('restored') is not True or trial.get('pending') is not False or trial.get('build_report_sha256')!=digest(build_path) or trial.get('private_identity',{}).get('firmware_sha256')!=build['candidate_firmware_sha256'] or len(trial.get('cases',[]))!=3 or any(c.get('metrics',{}).get('integrity_pass') is not True for c in trial['cases']) or trial['cases'][-1]['metrics']['gui'].get('radio_hold_seconds',0)<120):raise ValueError('Exact successful long physical trial required')
 paired=None;relay_files=None
 if variant=='rate-22':
  from tools.paired_rate22_backend_v20 import validate_relay
  from tools.build_rate22_relay_v20 import prepare
  from monitor.v20.q_support.board import source_files
  if relay_report is None:raise ValueError('Paired relay proof required')
  paired=validate_relay(relay_report,build,serial)
 old_bytes=RECEIPT.read_bytes();old=json.loads(old_bytes)
 files=candidate_sources(old,serial,variant);source=ROOT/'arduino/v20/oscilloscope'
 changes={'sketch/'+n:data for n,data in files.items() if old['v20_sources'].get('sketch/'+n)!=hashlib.sha256(data).hexdigest()}
 if set(changes)!=allowed[variant]:raise ValueError('Unexpected update scope')
 relay_root=ROOT/'arduino/v20/relay'
 if paired:
  relay_files=prepare({p.name:p.read_bytes() for p in source_files(source/'sketch')},{p.name:p.read_bytes() for p in source_files(relay_root)},old)
 new_sources=dict(old['v20_sources'],**{n:hashlib.sha256(b).hexdigest() for n,b in changes.items()})
 output=Path(output).resolve()
 if not output.is_relative_to(ROOT/'diagnosticos/resultados_v20'):raise ValueError('V20 output required')
 output.mkdir(exist_ok=False);path=output/'report.json';report=dict(schema=1,version=20,private=True,promoted=False,public_rates_changed=False,ok=False)
 save=lambda:atomic_report(path,report);save()
 config=json.loads((ROOT/'arduino/v20/unoq.json').read_text());board=Board(config);board.serial=serial
 backend=WavTrialBackend(serial);marker=pending_path(serial);token=uuid.uuid4().hex;folder='/tmp/serialmonitor-v20-pcm-install-'+token
 local_changed=False;launched=False;committed=False;snapshot=None;baseline=None
 with board_owner(serial,'install tested V20 PCM copy update'):
  if marker.exists():raise RuntimeError('Pending Q recovery; no update')
  baseline=backend.preflight();report['baseline']=baseline;save()
  with backend.receiver() as receiver:
   life=ReceiverLifecycle(receiver,baseline['identity'],journal_path=ReceiverLifecycle.prepare_journal(output/'sessions'));snapshot=life.capture()
  # Small permanent paired backup; full cache is kept only for rollback during update.
  backup=ROOT/'respaldos/parejas'/('v20_pre_'+variant.replace('-','_')+'_'+token);backup.mkdir(parents=True)
  (backup/'working_pair.json').write_bytes(old_bytes)
  import shutil
  board.run('pull',baseline['relay_binary'],str(backup/'relay.bin'),capture=True)
  if paired:
   with zipfile.ZipFile(backup/'relay_sources.zip','w',zipfile.ZIP_DEFLATED) as z:
    for n in old['relay_sources']:z.write(relay_root/n,n)
  atomic_report(backup/'manifest.json',dict(identity=old['identity'],v20_sources=old['v20_sources'],relay_sources=old['relay_sources']))
  with zipfile.ZipFile(backup/'sources.zip','w',zipfile.ZIP_DEFLATED) as z:
   for n in old['v20_sources']:z.write(source/n,n)
  with zipfile.ZipFile(backup/'sources.zip') as z:
   if set(z.namelist())!=set(old['v20_sources']) or any(hashlib.sha256(z.read(n)).hexdigest()!=h for n,h in old['v20_sources'].items()):raise RuntimeError('Backup source archive differs')
  if digest(backup/'relay.bin')!=old['identity']['relay_sha256']:raise RuntimeError('Backup relay differs')
  board.run('pull',baseline['firmware'],str(backup/'sketch.ino.bin'),capture=True)
  if digest(backup/'sketch.ino.bin')!=old['identity']['firmware_sha256']:raise RuntimeError('Backup BIN differs')
  report['paired_backup']=str(backup);save()
  atomic_report(marker,dict(action='install_pcm_copy',token=token,serial=serial,job=folder,report_path=str(path),snapshot=snapshot.to_dict(),identity=baseline['identity']))
  try:
   backend.remote('mkdir',folder)
   with tempfile.TemporaryDirectory() as d:
    archive=Path(d)/'candidate.zip'
    with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED) as z:
     for n,b in changes.items():z.writestr(n,b)
    payload=dict(variant=variant,baseline=baseline,boot=config['ready_boot'],bsp=load_contract()['bsp_files'],governor=backend.governor(),governor_path=GOVERNOR,old_sources=old['v20_sources'],new_sources=new_sources,changes=list(changes),firmware_sha256=build['candidate_firmware_sha256'],archive_sha256=digest(archive))
    if paired:payload['paired_relay_sha256']=paired['candidate_relay_sha256']
    report.update(job=folder,payload=payload);save();board.run('push',str(archive),folder+'/candidate.zip',capture=True)
   if paired:board.run('push',paired['relay_binary'],folder+'/relay.bin',capture=True)
   launched=True
   command='nohup '+shlex.join(['python3','-u','-c',JOB,folder,json.dumps(payload)])+' >'+shlex.quote(folder+'/job.log')+' 2>&1 </dev/null &'
   backend.remote('sh','-c',command);report['ready']=backend.ready(folder);save()
   board.run('pull',folder+'/baseline.tar.gz',str(backup/'full_cache_and_sources.tar.gz'),capture=True)
   if digest(backup/'full_cache_and_sources.tar.gz')!=report['ready']['backup_sha256']:raise RuntimeError('Full cache backup changed')
   # Verify actual hardware without trusting a receipt that has not been published.
   expected=dict(baseline['identity'],firmware_sha256=build['candidate_firmware_sha256'],relay_sha256=paired['candidate_relay_sha256'] if paired else baseline['identity']['relay_sha256'])
   backend.restore_governor(baseline,payload['governor'])
   with backend.receiver() as receiver:
    life=ReceiverLifecycle(receiver,expected,journal_path=ReceiverLifecycle.prepare_journal(output/'verification'))
    life.snapshot=replace(snapshot,identity=DeviceIdentity(**expected));verification=life.restore(10)
   if not verification['hardware_restored']:raise RuntimeError('Candidate snapshot verification failed')
   if backend.sha(baseline['firmware'])!=expected['firmware_sha256'] or backend.sha(baseline['relay_binary'])!=expected['relay_sha256']:raise RuntimeError('Candidate identity changed')
   if backend.inspect('serialmonitor-usb-stream-v20')['Id']!=baseline['relay']['Id']:raise RuntimeError('Relay ID changed')
   if not backend.inspect('serialmonitor-usb-stream-v20')['State']['Running'] or not backend.inspect(baseline['identity']['app'])['State']['Running']:raise RuntimeError('Updated pair not active')
   backend.restore_governor(baseline,payload['governor'])
   if backend.governor()!=payload['governor']:raise RuntimeError('Governor readback differs')
   from monitor.v20.q_support.backend import _relay_policy_equal
   if not _relay_policy_equal(baseline['relay'],backend.inspect('serialmonitor-usb-stream-v20'),baseline['relay_binary'],baseline['relay_binary']):raise RuntimeError('Relay configuration changed')
   for n,b in changes.items():local_changed=True;(source/n).write_bytes(b)
   if paired:
    for n in ('native_profiles.h','high_rate_profile.h'):(relay_root/n).write_bytes(relay_files[n])
    if manifest(relay_root)!=paired['candidate_relay_sources']:raise RuntimeError('Local relay sources differ')
   if manifest(source)!=new_sources:raise RuntimeError('Local sources differ')
   update=dict(build_report=str(Path(build_path).resolve()),build_report_sha256=digest(build_path),trial_report=str(trial_path),trial_report_sha256=digest(trial_path),baseline_sources=old['v20_sources'],baseline_firmware_sha256=old['identity']['firmware_sha256'])
   if paired:
    update.update(relay_build_report=str(Path(relay_report).resolve()),relay_build_report_sha256=digest(relay_report))
   if old.get('firmware_update') is not None:
    update['parent_receipt']=dict(path=str((backup/'working_pair.json').resolve()),sha256=hashlib.sha256(old_bytes).hexdigest())
   report.update(ok=True,private_firmware_activated=True,private_identity=expected,source_report=old['source_report'],source_report_sha256=old['source_report_sha256'],memory_contract=old['memory_contract'],v20_sources=new_sources,firmware_update=update,verification=verification,
    private_verification=dict(accepted_identity_equal=True,sources_exact=True,snapshot_equal=True,continuous=True,integrity_ok=True,cpu_equal=True,relay_configuration_verified=True))
   if paired:report['relay_sources']=paired['candidate_relay_sources']
   save();binding=output/'activation/report.json';binding.parent.mkdir();atomic_report(binding,report)
   atomic_report(RECEIPT,receipt_from_report(binding,serial))
   if installed_identity(serial,backend.runner,recovery_internal=True)!=expected:raise RuntimeError('Published connection identity differs')
   backend.remote('touch',folder+'/commit');terminal=backend.wait(folder);report['remote_terminal']=terminal;save()
   if terminal.get('committed') is not True:raise RuntimeError('Commit not confirmed')
   committed=True;report['ok']=True;save();marker.unlink()
  except BaseException as exc:
   report.update(ok=False,error=repr(exc))
   try:save()
   except OSError:pass
   if launched:
    backend.request_stop(folder);report['remote_terminal']=backend.wait(folder)
    if report['remote_terminal'].get('committed') is True:
     raise RuntimeError('Remote commit completed; retain new receipt and pending for reconciliation')
   if local_changed:
    with zipfile.ZipFile(backup/'sources.zip') as z:
     for n in changes:
      if n in z.namelist():(source/n).write_bytes(z.read(n))
      else:(source/n).unlink(missing_ok=True)
    if paired:
     with zipfile.ZipFile(backup/'relay_sources.zip') as z:
      for n in ('native_profiles.h','high_rate_profile.h'):(relay_root/n).write_bytes(z.read(n))
    atomic_report(RECEIPT,old)
   if launched:
    if backend.original_identity()!=baseline['identity']:raise RuntimeError('Rollback identity uncertain; preserve pending')
    with backend.receiver() as receiver:
     life=ReceiverLifecycle(receiver,baseline['identity'],journal_path=ReceiverLifecycle.prepare_journal(output/'rollback'));life.snapshot=snapshot;report['rollback']=life.restore(10)
    if not report['rollback']['hardware_restored']:raise RuntimeError('Rollback snapshot failed; preserve pending')
   marker.unlink();save()
  finally:
   if not marker.exists():
    backend.remote('python3','-c','import pathlib,shutil,sys;p=pathlib.Path(sys.argv[1]);assert p.name.startswith("serialmonitor-v20-pcm-install-") and not p.is_symlink();shutil.rmtree(p)',folder)
 return report

if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--serial',required=True);p.add_argument('--build-report',type=Path,required=True);p.add_argument('--trial-report',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--relay-report',type=Path);a=p.parse_args()
 r=install(a.build_report,a.trial_report,a.output,a.serial,relay_report=a.relay_report);print(json.dumps(dict(ok=r['ok'],error=r.get('error'))));sys.exit(0 if r['ok'] else 1)

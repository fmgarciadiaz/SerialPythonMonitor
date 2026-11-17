"""Bounded private V20 WAV firmware trial, with durable same-pair rollback.

Only explicit invocation operates Q. Never changes production sources/receipts.
A failed or interrupted uploader is never timed out, cancelled or overlapped.
"""
import argparse
from contextlib import contextmanager
import copy
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import signal
import subprocess
import sys
import tempfile
import time
import uuid
import zipfile

ROOT=Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:sys.path.insert(0,str(ROOT))
from monitor.v20.q_support.prepare import atomic_report
from monitor.v20.q_support.recovery import pending_path
from tools.trial_tcp_partial_v20 import TrialBackend, strict_screen, radio_result
from tools.build_wav_current_v20 import candidate_sources, digest


def validate_build(path, serial):
    """Local-only gate before board lease or remote calls."""
    from monitor.v20.q_support.working_pair import RECEIPT
    path=Path(path).resolve()
    if not path.is_relative_to(ROOT/'diagnosticos/resultados_v20'):
        raise ValueError('Build report must be local V20 diagnostic evidence')
    report=json.loads(path.read_text());receipt=json.loads(RECEIPT.read_text())
    files=candidate_sources(receipt,serial,report.get('variant','current-index'))
    control=report.get('remote_status',{}).get('control',{})
    expected=receipt['identity']
    if (report.get('ok') is not True or report.get('private') is not True or
            report.get('promoted') is not False or report.get('deploys') is not False or
            report.get('version')!=20 or report.get('receipt_sha256')!=digest(RECEIPT) or
            report.get('baseline_sources')!=receipt['v20_sources'] or
            report.get('identity_before')!=expected or report.get('identity_after')!=expected or
            control.get('matches_installed') is not True or control.get('exit_code')!=0 or
            control.get('sha256')!=expected['firmware_sha256'] or
            report.get('remote_status',{}).get('exit_code')!=0 or
            report.get('candidate_sources')!={n:hashlib.sha256(b).hexdigest() for n,b in files.items()}):
        raise ValueError('Exact successful source-bound build/control required')
    binary=path.parent/'sketch.ino.bin'
    sha=digest(binary)
    if sha!=report.get('candidate_firmware_sha256') or sha!=report.get('remote_status',{}).get('artifacts',{}).get('sketch.ino.bin',{}).get('sha256'):
        raise ValueError('Candidate firmware BIN changed')
    return dict(report,build_report_sha256=digest(path))


def app_files(build, serial, token):
    """One baseline app snapshot, with candidate sketch and name-only metadata."""
    from monitor.v20.q_support.working_pair import RECEIPT
    from monitor.v20.q_support.board import source_files
    receipt=json.loads(RECEIPT.read_text());root=ROOT/'arduino/v20/oscilloscope'
    files={p.relative_to(root).as_posix():p.read_bytes() for p in source_files(root)}
    if {n:hashlib.sha256(b).hexdigest() for n,b in files.items()}!=receipt['v20_sources']:
        raise ValueError('Baseline app changed before archive')
    for name,data in candidate_sources(receipt,serial,build.get('variant','current-index')).items():files['sketch/'+name]=data
    yaml=files['app.yaml'].decode()
    if yaml.count('name: Scope V20\n')!=1:raise ValueError('Exact app name anchor changed')
    files['app.yaml']=yaml.replace('name: Scope V20\n','name: Scope V20 DMA Trial '+token+'\n').encode()
    expected={n:hashlib.sha256(b).hexdigest() for n,b in files.items()}
    if {n.removeprefix('sketch/'):sha for n,sha in expected.items() if n.startswith('sketch/')}!=build['candidate_sources']:
        raise ValueError('Staged sketch differs from compiled candidate')
    return files,expected


JOB=r'''import copy,fcntl,http.client,hashlib,json,os,pathlib,re,socket,subprocess,sys,time,zipfile
folder=pathlib.Path(sys.argv[1]);cfg=json.loads(sys.argv[2]);baseline=cfg['baseline']
errors=[];candidate=None;owned=False;mutated=False;app_created=False;trial_window={}

def state(phase,**values):
 p=folder/'status.tmp';p.write_text(json.dumps(dict(pid=os.getpid(),state='done' if phase=='done' else 'running',phase=phase,app_created=app_created,trial_window=trial_window,**values)));p.replace(folder/'status.json')
def run(*args):return subprocess.check_output(args,text=True).strip()
def inspect(name):return json.loads(run('docker','inspect',name))[0]
def sha(path):return run('sha256sum',str(path)).split()[0]
def check_bsp():
 for path,expected in cfg['bsp'].items():
  if sha(path)!=expected:raise RuntimeError('BSP changed: '+path)
def check_original():
 check_bsp()
 if sha(baseline['firmware'])!=baseline['identity']['firmware_sha256']:raise RuntimeError('Original firmware changed')
 if sha(baseline['relay_binary'])!=baseline['identity']['relay_sha256']:raise RuntimeError('Original relay binary changed')
 if inspect(baseline['relay']['Id'])['Id']!=baseline['relay']['Id']:raise RuntimeError('Original relay ID changed')
def reset_ready():
 boot=cfg['boot'];run('gpioset','-c',boot['chip'],'-t0',str(boot['reset_line'])+'=0')
 try:run('gpioset','-c',boot['chip'],'-t0',str(boot['ready_line'])+'=1')
 finally:run('gpioset','-c',boot['chip'],'-t0',str(boot['reset_line'])+'=1')
def policy(info):
 h=copy.deepcopy(info['HostConfig']);c=copy.deepcopy(info['Config'])
 c.pop('Hostname',None);c.pop('Domainname',None);c['Image']=info['Image']
 return c,h
def create():
 class Unix(http.client.HTTPConnection):
  def connect(self):
   self.sock=socket.socket(socket.AF_UNIX,socket.SOCK_STREAM);self.sock.connect('/var/run/docker.sock')
 c,h=policy(baseline['relay']);c['HostConfig']=h
 conn=Unix('localhost');conn.request('POST','/containers/create?name='+cfg['candidate_name'],json.dumps(c),{'Content-Type':'application/json'})
 response=conn.getresponse();body=response.read();conn.close()
 if response.status!=201:raise RuntimeError('Docker create failed: '+body.decode())
 return json.loads(body)['Id']
lock=open('/tmp/serialmonitor-v20-recovery.lock','a+')
try:
 try:fcntl.flock(lock.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB);owned=True
 except BlockingIOError:state('done',exit_status=75,error='Another remote recovery owns Q');sys.exit(75)
 state('preflight')
 token=cfg['token'];app=pathlib.Path(cfg['private_app'])
 if not re.fullmatch('[0-9a-f]{32}',token) or str(app)!='/home/arduino/ArduinoApps/scope-v20-dma-trial-'+token:raise RuntimeError('Unsafe private app path')
 if cfg['candidate_name']!='serialmonitor-usb-stream-v20-wav-'+token or cfg['private_container']!=app.name+'-main-1':raise RuntimeError('Unsafe owned container names')
 if not re.fullmatch('[a-z][a-z0-9_-]{0,63}',cfg['governor']):raise RuntimeError('Invalid governor')
 if cfg.get('ready_seconds',120) not in (120,180,300):raise RuntimeError('Invalid trial deadline')
 check_original()
 if not inspect(baseline['relay']['Id'])['State']['Running']:raise RuntimeError('Original relay not active')
 archive=folder/'app.zip'
 if sha(archive)!=cfg['archive_sha256']:raise RuntimeError('Archive changed')
 with zipfile.ZipFile(archive) as z:
  if set(z.namelist())!=set(cfg['sources']):raise RuntimeError('Archive manifest differs')
  for n in z.namelist():
   if pathlib.PurePosixPath(n).is_absolute() or '..' in pathlib.PurePosixPath(n).parts or '.cache' in pathlib.PurePosixPath(n).parts:raise RuntimeError('Unsafe archive entry')
   if hashlib.sha256(z.read(n)).hexdigest()!=cfg['sources'][n]:raise RuntimeError('Archive source changed: '+n)
  app.mkdir();app_created=True;z.extractall(app)
 state('activation')
 # Relay must stop before any app stop, reset or uploader.
 mutated=True;run('docker','stop','--time','3',baseline['relay']['Id'])
 if inspect(baseline['relay']['Id'])['State']['Running']:raise RuntimeError('Original relay still running; no uploader started')
 run('arduino-app-cli','app','stop',baseline['app_root'])
 if inspect(baseline['app']['Id'])['State']['Running']:raise RuntimeError('Original app still running; no uploader started')
 reset_ready()
 # Fresh unique app requires prepare; no timeout/kill is applied to this uploader.
 run('arduino-app-cli','app','start',str(app))
 check_bsp()
 if sha(app/'.cache/sketch/sketch.ino.bin')!=cfg['firmware_sha256']:raise RuntimeError('Private cached BIN differs from compiled candidate')
 private=inspect(cfg['private_container'])
 if not private['State']['Running'] or private['Config']['Labels'].get('com.docker.compose.project.working_dir')!=str(app/'.cache'):raise RuntimeError('Private app identity differs')
 candidate=create();expected_c,expected_h=policy(baseline['relay']);actual_c,actual_h=policy(inspect(candidate))
 for key in ('Env','Entrypoint','Cmd','User','WorkingDir','Image'):
  if expected_c.get(key)!=actual_c.get(key):raise RuntimeError('Private relay config differs: '+key)
 for key in ('NetworkMode','ReadonlyRootfs','CapAdd','CapDrop','SecurityOpt','Devices','Binds','Mounts','Privileged','RestartPolicy'):
  if expected_h.get(key)!=actual_h.get(key):raise RuntimeError('Private relay host policy differs: '+key)
 run('docker','start',candidate);started=time.monotonic()
 while 'SPI ready: first verified frame' not in subprocess.check_output(['docker','logs','--tail','100',candidate],stderr=subprocess.STDOUT,text=True):
  if time.monotonic()-started>15:raise RuntimeError('Private SPI startup timeout')
  if not inspect(candidate)['State']['Running']:raise RuntimeError('Private relay stopped')
  time.sleep(.2)
 ready=time.monotonic();trial_window.update(entered_monotonic=ready,entered_wall=time.time(),deadline_seconds=cfg.get('ready_seconds',120))
 state('ready',candidate_id=candidate,deadline_seconds=cfg.get('ready_seconds',120))
 while not (folder/'stop').exists() and time.monotonic()-ready<cfg.get('ready_seconds',120):time.sleep(.2)
 trial_window.update(held_seconds=time.monotonic()-ready,held_wall_seconds=time.time()-trial_window['entered_wall'],stop_requested=(folder/'stop').exists())
except BaseException as exc:errors.append(repr(exc))
finally:
 if owned:
  state('rollback',candidate_id=candidate)
  if mutated:
   try:
    if candidate:run('docker','stop','--time','3',candidate)
   except BaseException as exc:errors.append('stop private relay: '+repr(exc))
   try:
    if candidate and inspect(candidate)['State']['Running']:raise RuntimeError('Private relay still running; no uploader started')
    if inspect(baseline['relay']['Id'])['State']['Running']:run('docker','stop','--time','3',baseline['relay']['Id'])
    if inspect(baseline['relay']['Id'])['State']['Running']:raise RuntimeError('Original relay still running; no uploader started')
    if app_created:
     try:run('arduino-app-cli','app','stop',cfg['private_app'])
     except BaseException as exc:errors.append('stop private app: '+repr(exc))
    # A failed app start may leave a container; fail closed if it cannot be proven stopped.
    names=run('docker','ps','--format','{{.Names}}').splitlines()
    if cfg['private_container'] in names:raise RuntimeError('Private app still running; no uploader started')
    run('arduino-app-cli','app','stop',baseline['app_root']);reset_ready()
    run('arduino-app-cli','app','start',baseline['app_root'],'--no-prepare');check_original()
    run('docker','start',baseline['relay']['Id'])
    script="import pathlib,re,sys;v=sys.argv[1];assert re.fullmatch('[a-z][a-z0-9_-]{0,63}',v);p=pathlib.Path('/scope_cpu_governor');p.write_text(v);assert p.read_text().strip()==v"
    run('docker','exec','--user','0:0',baseline['relay']['Id'],'python3','-c',script,cfg['governor'])
    if pathlib.Path(cfg['governor_path']).read_text().strip()!=cfg['governor']:raise RuntimeError('Governor restore differs')
   except BaseException as exc:errors.append('restore original: '+repr(exc))
  state('done',candidate_id=candidate,exit_status=1 if errors else 0,errors=errors)
'''


class WavTrialBackend(TrialBackend):
    def launch_trial(self, baseline, build, folder, token, record=lambda payload:None):
        from monitor.v20.memory_contract import load_contract
        from monitor.v20.q_support.backend import GOVERNOR
        from monitor.v20.q_support.board import Board
        config=json.loads((ROOT/'arduino/v20/unoq.json').read_text())
        files,sources=app_files(build,self.serial,token)
        private_app='/home/arduino/ArduinoApps/scope-v20-dma-trial-'+token
        payload=dict(baseline=baseline,boot=config['ready_boot'],bsp=load_contract()['bsp_files'],
            token=token,private_app=private_app,private_container=private_app.rsplit('/',1)[-1]+'-main-1',
            candidate_name='serialmonitor-usb-stream-v20-wav-'+token,
            firmware_sha256=build['candidate_firmware_sha256'],sources=sources,
            governor_path=GOVERNOR,governor=self.governor())
        payload['ready_seconds']=getattr(self,'ready_seconds',120)
        if not re.fullmatch('[a-z][a-z0-9_-]{0,63}',payload['governor']):raise RuntimeError('Invalid governor')
        board=Board(config);board.serial=self.serial
        with tempfile.TemporaryDirectory(prefix='wav-trial-') as temporary:
            archive=Path(temporary)/'app.zip'
            with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED) as out:
                for name,data in files.items():out.writestr(name,data)
            payload['archive_sha256']=digest(archive);record(payload)
            self.remote('mkdir',folder)  # Never reuse or overwrite a prior job.
            board.run('push',str(archive),folder+'/app.zip',capture=True)
        command='nohup '+shlex.join(['python3','-u','-c',JOB,folder,json.dumps(payload)])
        self.remote('sh','-c',command+' >'+shlex.quote(folder+'/job.log')+' 2>&1 </dev/null &')
        return payload

    def private_identity(self, baseline, build, token, candidate_id):
        from monitor.v20.memory_contract import verify_runner
        from monitor.v20.q_support.backend import _relay_policy_equal
        verify_runner(self.serial,self.runner)
        root='/home/arduino/ArduinoApps/scope-v20-dma-trial-'+token
        app=root.rsplit('/',1)[-1]+'-main-1';relay=self.inspect('serialmonitor-usb-stream-v20-wav-'+token)
        private=self.inspect(app);running=self.remote('docker','ps','--format','{{.Names}}').splitlines()
        if (relay['Id']!=candidate_id or not relay['State']['Running'] or not private['State']['Running'] or
                baseline['identity']['app'] in running or 'serialmonitor-usb-stream-v20' in running or
                [n for n in running if n.startswith('scope-') and n.endswith('-main-1')]!=[app] or
                private['Config']['Labels'].get('com.docker.compose.project.working_dir')!=root+'/.cache' or
                not _relay_policy_equal(baseline['relay'],relay,baseline['relay_binary'],baseline['relay_binary']) or
                self.sha(baseline['relay_binary'])!=baseline['identity']['relay_sha256'] or
                self.sha(root+'/.cache/sketch/sketch.ino.bin')!=build['candidate_firmware_sha256'] or
                self.sha(baseline['firmware'])!=baseline['identity']['firmware_sha256']):
            raise RuntimeError('Private WAV app/firmware/relay binding failed')
        return dict(baseline['identity'],app=app,firmware_sha256=build['candidate_firmware_sha256'])

    def cleanup_owned(self,payload,terminal,folder):
        """Only after local exact snapshot restoration; no generic app deletion."""
        token=payload['token'];root='/home/arduino/ArduinoApps/scope-v20-dma-trial-'+token
        if (not re.fullmatch('[0-9a-f]{32}',token) or payload['private_app']!=root or
                folder!='/tmp/serialmonitor-v20-recovery-'+token or terminal.get('state')!='done' or
                payload['candidate_name']!='serialmonitor-usb-stream-v20-wav-'+token or
                payload['private_container']!=root.rsplit('/',1)[-1]+'-main-1'):
            raise RuntimeError('Unsafe cleanup binding')
        names=self.remote('docker','ps','-a','--format','{{.Names}}').splitlines()
        candidate=terminal.get('candidate_id')
        if payload['candidate_name'] in names:
            info=self.inspect(payload['candidate_name'])
            if not candidate or info['Id']!=candidate or info['State']['Running']:raise RuntimeError('Private relay cleanup identity differs')
            if getattr(self,'output_dir',None) is not None:
                try:
                    logs=self.remote('sh','-c',shlex.join(['docker','logs','--tail','80',candidate])+' 2>&1')
                    (Path(self.output_dir)/'private_relay.log').write_text(logs[-65536:])
                except Exception as exc:
                    (Path(self.output_dir)/'private_relay_log_error.txt').write_text(str(exc))
            self.remote('docker','rm',candidate)
        elif candidate:
            # Absence by name alone is insufficient if the same ID was renamed.
            ids=self.remote('docker','ps','-a','--no-trunc','--format','{{.ID}}').splitlines()
            if candidate in ids:raise RuntimeError('Private relay was renamed; preserve owned evidence')
        if terminal.get('app_created'):
            if payload['private_container'] in names:
                info=self.inspect(payload['private_container'])
                if info['State']['Running'] or info['Config']['Labels'].get('com.docker.compose.project.working_dir')!=root+'/.cache':raise RuntimeError('Private app cleanup identity differs')
                self.remote('docker','rm',info['Id'])
            self.remote('python3','-c','import pathlib,shutil,sys;p=pathlib.Path(sys.argv[1]);assert not p.is_symlink();shutil.rmtree(p) if p.exists() else None',root)
        # Terminal receipt must outlive the local pending marker for crash recovery.
        return dict(app_removed=bool(terminal.get('app_created')),stage_removed=False)

    def cleanup_job(self,payload,folder):
        token=payload['token']
        if not re.fullmatch('[0-9a-f]{32}',token) or folder!='/tmp/serialmonitor-v20-recovery-'+token:
            raise RuntimeError('Unsafe job cleanup binding')
        project='scope-v20-dma-trial-'+token;network=project+'_default'
        network_removed=False
        names=self.remote('docker','network','ls','--format','{{.Name}}').splitlines()
        if network in names:
            info=json.loads(self.remote('docker','network','inspect',network))[0]
            if (info['Name']!=network or info.get('Containers') or
                    info.get('Labels',{}).get('com.docker.compose.project')!=project):
                raise RuntimeError('Private network cleanup ownership differs')
            self.remote('docker','network','rm',info['Id']);network_removed=True
        self.remote('python3','-c','import pathlib,shutil,sys;p=pathlib.Path(sys.argv[1]);assert not p.is_symlink();shutil.rmtree(p) if p.exists() else None',folder)
        return dict(stage_removed=True,network_removed=network_removed)



def radio_screen(serial, build_path, build, baseline, token, candidate_id, output, hold_seconds=20, *, target_bits=8, target_rate=None):
    from tools.gui_wav_current_v20 import ENV,SHA_ENV,HOST_FILES
    target_rate=target_rate if target_rate is not None else (2222222 if build.get('variant')=='rate-22' else 2000000)
    tuning_khz=min(710,10*int((target_rate/2-10000)/10000))
    binding=output/'trial_binding.json'
    atomic_report(binding,dict(version=20,private=True,promoted=False,serial=serial,
        owner_pid=os.getpid(),build_path=str(Path(build_path).resolve()),build=build,
        host_sources={name:digest(ROOT/name) for name in HOST_FILES},
        baseline=baseline,token=token,candidate_id=candidate_id,target_bits=target_bits,target_rate=target_rate))
    env=dict(os.environ,**{ENV:str(binding.resolve()),SHA_ENV:digest(binding),
                          'PYTHONFAULTHANDLER':'1'})
    command=[sys.executable,str(ROOT/'tools/gui_wav_current_v20.py'),'--trial-binding',str(binding.resolve()),
        '--serial',serial,'--output',str((output/'gui.json').resolve()),'--bits',str(target_bits),'--rate',str(target_rate),
        '--frequency-khz',str(tuning_khz),'--duration',str(hold_seconds+20),'--hold-radio-seconds',str(hold_seconds),'--no-retune']
    atomic_report(output/'gui_command.json',dict(command=command,deadline_seconds=hold_seconds+70,binding_sha256=digest(binding)))
    timed_out=False
    with (output/'gui.log').open('w') as log:
        process=subprocess.Popen(command,env=env,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
        try:process.wait(timeout=hold_seconds+60)
        except subprocess.TimeoutExpired:
            timed_out=True;os.killpg(process.pid,signal.SIGTERM)
            try:process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid,signal.SIGKILL);process.wait(timeout=5)
        finally:
            # Any orphaned GUI receiver must exit before remote rollback/upload.
            try:os.killpg(process.pid,signal.SIGKILL)
            except ProcessLookupError:pass
            process.wait(timeout=5)
    gui=json.loads((output/'gui.json').read_text()) if (output/'gui.json').exists() else {}
    wire=json.loads((output/'wire_metrics.json').read_text()) if (output/'wire_metrics.json').exists() else {}
    from monitor.v20.receiver.unoq_acquisition import Configuration
    result=radio_result(gui,wire,process.returncode,queue_capacity=Configuration(target_bits,target_rate)._native.get('queue_slots',4))
    if build.get('variant') in ('chunk-profile','prepare-profile'):
        from tools.trial_tcp_partial_v20 import RADIO_ASSERTIONS
        path=output/'profile.json'
        profile=json.loads(path.read_text()) if path.exists() else {}
        snapshots=profile.get('snapshots',[])
        required=('prepare_total','word_copy','slot_release') if build.get('variant')=='prepare-profile' else ('decode_chunk','poll_chunk','validate','publish','copy','flush','descriptor','submit_chunk')
        measured=bool(snapshots) and all(snapshots[-1]['stats'][name]['count']>0 for name in required)
        result.update(profile=profile,private_reserve=None,performance_acceptance_eligible=False)
        result['integrity_pass']=bool(process.returncode==0 and gui.get('errors')==[]
            and all(gui.get('assertions',{}).get(name) is True for name in RADIO_ASSERTIONS)
            and gui.get('radio_hold_seconds',0)>=hold_seconds and gui.get('radio_played_samples',0)>0
            and profile.get('performance_acceptance_eligible') is False
            and profile.get('frames',0)>0 and profile.get('samples',0)>0 and len(snapshots)>=3 and measured)
    if str(build.get('paired_relay',{}).get('variant','')).endswith('-timing'):
        result.update(performance_acceptance_eligible=False,private_reserve=None)
    result.update(returncode=process.returncode,timed_out=timed_out)
    result['integrity_pass']=result['integrity_pass'] and not timed_out and gui.get('radio_hold_seconds',0)>=hold_seconds
    return result


def validate_rf_proof(path, build):
    if path is None:
        raise ValueError('RADIO requires the successful RF proof for this build')
    path=Path(path).resolve()
    if not path.is_relative_to(ROOT/'diagnosticos/resultados_v20'):
        raise ValueError('Local V20 RF proof required')
    proof=json.loads(path.read_text())
    cases=proof.get('cases',[])
    if (proof.get('ok') is not True or proof.get('private') is not True
            or proof.get('promoted') is not False or proof.get('pending') is not False
            or proof.get('restored') is not True or proof.get('governor_equal') is not True
            or proof.get('kind')!='wav_current_firmware'
            or proof.get('build_report_sha256')!=build['build_report_sha256']
            or proof.get('private_identity',{}).get('firmware_sha256')!=build['candidate_firmware_sha256']
            or len(cases)!=2 or [(c.get('bits'),c.get('rate')) for c in cases]!=[(14,40000),(8,2000000)]
            or not all(c.get('metrics',{}).get('integrity_pass') is True for c in cases)):
        raise ValueError('RF proof is not an exact successful restored trial')
    return digest(path)


def trial(serial, build_path, output, *, backend=None, owner=None, validate=validate_build, radio=False, rf_proof=None, radio_after_rf=False, radio_hold_seconds=20, rf_cases=None, radio_target=None):
    from monitor.v20.board_owner import board_owner
    from monitor.v20.io.receiver_lifecycle import ReceiverLifecycle
    from monitor.v20.receiver.unoq_acquisition import Configuration
    from monitor.v20.receiver.unoq_wav import State
    if radio_hold_seconds not in (20,120) or (radio_hold_seconds!=20 and not (radio or radio_after_rf)):
        raise ValueError('Long hold requires an audio trial; choose 20 or 120 seconds')
    backend = backend or WavTrialBackend(serial)
    owner = owner or board_owner
    output = Path(output);output.mkdir(parents=True, exist_ok=False)
    report = dict(version=20, private=True, promoted=False, ok=False, cases=[],kind="wav_current_firmware",radio=radio,radio_after_rf=radio_after_rf)
    save = lambda: atomic_report(output / 'report.json', report)
    marker = pending_path(serial);baseline=None;snapshot=None
    previous_signals={sig:signal.getsignal(sig) for sig in (signal.SIGINT,signal.SIGTERM)}
    try:
        build = validate(build_path, serial)  # MUST precede owner/preflight/remote.
        if build.get('variant') in ('rate-22','higher-rates','higher-rates15','higher-rates-poll250','higher-rates-pack8','higher-rates-rearm','higher-rates-fault','higher-rates-2500','higher-rates-2500-detail') and not build.get('paired_relay'):
            raise ValueError('Rate-22 trial requires source-bound paired relay wrapper')
        if rf_cases is not None:
            from tools.trial_higher_rates_v20 import candidate_rows
            allowed={(b,160000000//t) for b,t,_ in candidate_rows(build.get('variant'))}
            if build.get('variant') not in ('higher-rates','higher-rates15','higher-rates-poll250','higher-rates-pack8','higher-rates-rearm','higher-rates-fault','higher-rates-2500','higher-rates-2500-detail') or radio or not rf_cases or len(rf_cases)>4 or sum(c[2] for c in rf_cases)>180 or any((b,r) not in allowed or seconds not in (10,20,60,120) for b,r,seconds in rf_cases):
                raise ValueError('Unsupported private RF cases')
        higher=build.get('variant') in ('higher-rates','higher-rates15','higher-rates-poll250','higher-rates-pack8','higher-rates-rearm','higher-rates-fault','higher-rates-2500','higher-rates-2500-detail')
        if radio_target is not None:
            if (not higher or radio or not radio_after_rf or not rf_cases or len(rf_cases)!=1
                    or tuple(radio_target)!=tuple(rf_cases[0][:2])):
                raise ValueError('Private RADIO target must match the single RF screen')
        elif higher and (radio or radio_after_rf):
            raise ValueError('Explicit private RADIO target required')
        target_bits,target_rate=radio_target if radio_target is not None else (8,2222222 if build.get('variant')=='rate-22' else 2000000)
        if radio:report['rf_proof_sha256']=validate_rf_proof(rf_proof,build)
        backend.output_dir=output
        if radio_after_rf or rf_cases is not None:backend.ready_seconds=180
        if radio_hold_seconds==120 or (rf_cases is not None and sum(c[2] for c in rf_cases)>90):backend.ready_seconds=300
        instrumented=str(build.get('paired_relay',{}).get('variant','')).endswith('-timing')
        if instrumented:report['performance_acceptance_eligible']=False
        report['build_report_sha256'] = build['build_report_sha256'];save()
        journal = ReceiverLifecycle.prepare_journal(output / 'sessions')
        with owner(serial, 'private bounded V20 WAV firmware trial'):
            if marker.exists():raise RuntimeError('Pending recovery; reconcile before a new trial')
            baseline = backend.preflight();report['baseline']=baseline;save()
            if baseline['identity'] != build['identity_before']:raise RuntimeError('Live baseline differs from build')
            with backend.receiver() as receiver:
                lifecycle = ReceiverLifecycle(receiver, baseline['identity'], journal_path=journal)
                snapshot = lifecycle.capture()
                if receiver.wav_status.state != State.IDLE:raise RuntimeError('Baseline requires WAV IDLE')
            token = uuid.uuid4().hex;folder='/tmp/serialmonitor-v20-recovery-' + token
            report['job']=folder
            atomic_report(marker, dict(token=token,serial=serial,identity=baseline['identity'],
                                       relay_id=baseline['relay']['Id'],action='private_tcp_trial',kind='wav_current_firmware',
                                       report_path=str((output/'report.json').resolve()),snapshot=snapshot.to_dict()))
            save()
            try:
                def record_payload(payload):
                    report['launch_payload']=payload;save()
                launch_started=time.monotonic()
                backend.launch_trial(baseline, build, folder, token, record_payload)
                report['launch_elapsed_seconds']=time.monotonic()-launch_started;save()
                ready = backend.ready(folder);report['ready']=ready;save()
                identity = backend.private_identity(baseline,build,token,ready['candidate_id'])
                report['private_identity']=identity
                report['normal_identity_rejection']=backend.normal_rejection();save()
                if radio:
                    case=dict(bits=target_bits,rate=target_rate,a0_rate=40000,seconds=radio_hold_seconds,scenario='native_gui_radio_a0')
                    report['cases'].append(case);save()
                    case['metrics']=radio_screen(serial,build_path,build,baseline,token,ready['candidate_id'],output,hold_seconds=radio_hold_seconds,**(dict(target_bits=target_bits,target_rate=target_rate) if higher else {}));save()
                    if not case['metrics']['integrity_pass']:raise RuntimeError('Native GUI RADIO/A0 trial failed')
                else:
                    with backend.receiver() as receiver:
                        for bits,rate,seconds in (((14,40000,10),)+tuple(rf_cases) if rf_cases is not None else ((14,40000,10),(8,target_rate,20))):
                            case=dict(bits=bits,rate=rate,seconds=seconds);report['cases'].append(case);save()
                            case_started=time.monotonic();case_wall=time.time()
                            try:
                                measured=strict_screen(receiver,Configuration(bits,rate),seconds)
                            finally:
                                case['operation_elapsed_seconds']=time.monotonic()-case_started
                                case['operation_wall_seconds']=time.time()-case_wall
                                save()
                            if build.get('variant') in ('chunk-profile','prepare-profile'):
                                keep=('profile','elapsed_seconds','validated_samples','required_samples','duration_pass',
                                      'quantity_pass','dropped','fatal','applied_request_id','applied_epoch','integrity_pass')
                                measured={k:v for k,v in measured.items() if k in keep}
                                measured['performance_acceptance_eligible']=False
                            if instrumented:measured['performance_acceptance_eligible']=False
                            case['metrics']=measured;save()
                    if radio_after_rf:
                        backend.private_identity(baseline,build,token,ready['candidate_id'])
                        case=dict(bits=target_bits,rate=target_rate,a0_rate=40000,seconds=radio_hold_seconds,scenario='native_gui_radio_a0_after_rf')
                        report['cases'].append(case);save()
                        case['metrics']=radio_screen(serial,build_path,build,baseline,token,ready['candidate_id'],output,hold_seconds=radio_hold_seconds,**(dict(target_bits=target_bits,target_rate=target_rate) if higher else {}));save()
                        if not case['metrics']['integrity_pass']:raise RuntimeError('Native GUI RADIO/A0 profiling failed')
                backend.private_identity(baseline,build,token,ready['candidate_id'])
            finally:
                for sig in (signal.SIGINT, signal.SIGTERM):
                    if __import__('threading').current_thread() is __import__('threading').main_thread():
                        signal.signal(sig, signal.SIG_IGN)
                # Even launch timeout might mean the remote supervisor is alive.
                # A stop sentinel never cancels the uploader; it shortens ready.
                try:backend.request_stop(folder)
                except Exception as exc:report['stop_request_error']=repr(exc);save()
                report['remote_terminal']=backend.wait(folder);save()
                if backend.original_identity()!=baseline['identity']:raise RuntimeError('Original identity not restored')
                with backend.receiver() as receiver:
                    lifecycle=ReceiverLifecycle(receiver,baseline['identity'],journal_path=journal)
                    lifecycle.snapshot=snapshot
                    report['restoration']=lifecycle.restore(10);save()
                    if not report['restoration']['hardware_restored']:raise RuntimeError('Original snapshot restore failed')
                if backend.original_identity()!=baseline['identity']:raise RuntimeError('Identity changed during restore')
                backend.restore_governor(baseline,report['launch_payload']['governor'])
                governor=backend.governor()
                report['governor_after']=governor
                report['governor_equal']=governor==report['launch_payload']['governor']
                save()
                if not report['governor_equal']:raise RuntimeError('Governor differs after snapshot restoration')
                report['restored']=True;save()
                report['cleanup']=backend.cleanup_owned(report['launch_payload'],report['remote_terminal'],folder);save()
                marker.unlink()
                try:report['cleanup'].update(backend.cleanup_job(report['launch_payload'],folder))
                except Exception as exc:report['cleanup_error']=repr(exc)
                save()
            report['ok']=bool(report.get('remote_terminal',{}).get('exit_status')==0
                and report.get('restored') and report.get('normal_identity_rejection',{}).get('rejected')
                and len(report['cases'])==(1 if radio else 1+len(rf_cases)+int(radio_after_rf) if rf_cases is not None else 3 if radio_after_rf else 2) and all(c.get('metrics',{}).get('integrity_pass') is True for c in report['cases']))
    except BaseException as exc:
        report['error']=repr(exc)
    finally:
        if __import__('threading').current_thread() is __import__('threading').main_thread():
            for sig,handler in previous_signals.items():signal.signal(sig,handler)
        report['pending']=marker.exists();save()
    return report



def resume_pending(serial, *, backend=None):
    """Reconcile the same durable job, then exact saved snapshot; never new upload."""
    from monitor.v20.board_owner import board_owner
    from monitor.v20.io.receiver_lifecycle import ReceiverLifecycle
    from monitor.v20.io.device_snapshot import DeviceSnapshot
    backend=backend or WavTrialBackend(serial);marker=pending_path(serial)
    with board_owner(serial,'reconcile private WAV firmware trial'):
        pending=json.loads(marker.read_text());token=pending.get('token','')
        if (pending.get('serial')!=serial or pending.get('kind')!='wav_current_firmware' or
                pending.get('action')!='private_tcp_trial' or not re.fullmatch('[0-9a-f]{32}',token)):
            raise RuntimeError('Not a WAV firmware pending job')
        path=Path(pending['report_path']).resolve()
        if not path.is_relative_to(ROOT/'diagnosticos/resultados_v20'):raise RuntimeError('Unsafe pending report')
        report=json.loads(path.read_text());payload=report['launch_payload'];baseline=report['baseline']
        backend.output_dir=path.parent
        if payload['token']!=token or payload['baseline']!=baseline or baseline['identity']!=pending['identity'] or baseline['relay']['Id']!=pending['relay_id']:
            raise RuntimeError('Pending report binding differs')
        folder='/tmp/serialmonitor-v20-recovery-'+token
        report['ok']=False;report['reconciled']=True
        try:
            backend.request_stop(folder);report['remote_terminal']=backend.wait(folder)
            if backend.original_identity()!=baseline['identity']:raise RuntimeError('Original identity not restored')
            with backend.receiver() as receiver:
                lifecycle=ReceiverLifecycle(receiver,baseline['identity'])
                lifecycle.snapshot=DeviceSnapshot.from_dict(pending['snapshot'])
                report['restoration']=lifecycle.restore(10)
                if not report['restoration']['hardware_restored']:raise RuntimeError('Original exact snapshot restore failed')
            if backend.original_identity()!=baseline['identity']:raise RuntimeError('Identity changed during restoration')
            backend.restore_governor(baseline,payload['governor'])
            report['governor_after']=backend.governor()
            report['governor_equal']=report['governor_after']==payload['governor']
            if not report['governor_equal']:raise RuntimeError('Governor restoration differs')
            report['restored']=True
            atomic_report(path,report)
            report['cleanup']=backend.cleanup_owned(payload,report['remote_terminal'],folder)
            marker.unlink()
            try:report['cleanup'].update(backend.cleanup_job(payload,folder))
            except Exception as exc:report['cleanup_error']=repr(exc)
        except BaseException as exc:report['reconciliation_error']=repr(exc)
        report['pending']=marker.exists();atomic_report(path,report)
        return report


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--serial',required=True)
    parser.add_argument('--build-report',type=Path)
    parser.add_argument('--output',type=Path)
    parser.add_argument('--resume-pending',action='store_true')
    parser.add_argument('--radio',action='store_true')
    parser.add_argument('--rf-proof',type=Path)
    parser.add_argument('--radio-after-rf',action='store_true',help='RF screens then audio in one bounded activation')
    parser.add_argument('--radio-hold-seconds',type=int,choices=(20,120),default=20)
    args=parser.parse_args()
    if args.resume_pending:
        if args.build_report or args.output:parser.error('Resume uses only the saved pending job')
        result=resume_pending(args.serial)
        print(json.dumps(dict(ok=result['ok'],restored=result.get('restored',False),pending=result['pending'])))
        return 0 if result.get('restored') and not result['pending'] else 1
    if not args.build_report or not args.output:parser.error('--build-report and --output required')
    if args.radio != bool(args.rf_proof):parser.error('--radio requires --rf-proof; RF trials do not use it')
    if args.radio and args.radio_after_rf:parser.error('Choose standalone or combined audio trial')
    if not args.output.resolve().is_relative_to(ROOT/'diagnosticos/resultados_v20'):
        parser.error('Output must be a new diagnosticos/resultados_v20 directory')
    def cancel(*_):raise KeyboardInterrupt('Trial cancelled; durable rollback remains owned')
    for sig in (signal.SIGINT,signal.SIGTERM):signal.signal(sig,cancel)
    result=trial(args.serial,args.build_report,args.output,radio=args.radio,rf_proof=args.rf_proof,radio_after_rf=args.radio_after_rf,radio_hold_seconds=args.radio_hold_seconds)
    print(json.dumps(dict(ok=result['ok'],restored=result.get('restored',False),pending=result['pending'],error=result.get('error'))))
    return 0 if result['ok'] else 1


if __name__=='__main__':raise SystemExit(main())

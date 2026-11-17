"""Private relay trial with a durable Q-owned deadline and same-pair rollback.

Never changes sources, receipts, public rates or firmware selection. App reloads
can compile/upload the existing app; they deliberately have no subprocess timeout.
"""
import argparse
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import signal
import subprocess
import sys
import time
import uuid

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from monitor.v20.q_support.prepare import atomic_report
from monitor.v20.q_support.recovery import RecoveryBackend, RemoteJobFailed, pending_path


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def validate_build(path, serial):
    """Entirely local and completed before any Q operation."""
    from monitor.v20.q_support.board import source_files
    from monitor.v20.q_support.working_pair import RECEIPT
    path = Path(path).resolve()
    report = json.loads(path.read_text())
    receipt = json.loads(RECEIPT.read_text())
    expected = receipt['identity']
    if (not report.get('ok') or report.get('private') is not True
            or report.get('promoted') is not False or report.get('deploys') is not False
            or expected['board_serial'] != serial
            or report.get('identity_before') != expected or report.get('identity_after') != expected):
        raise ValueError('Build does not bind the unchanged working V20 identity')
    stage = report.get('stage', '')
    if not re.fullmatch('/home/arduino/.cache/serialmonitor/v20-tcp-partial-[0-9a-f]{32}', stage):
        raise ValueError('Invalid private candidate stage')
    source = ROOT / 'arduino/v20/relay'
    current = {p.relative_to(source).as_posix(): digest(p) for p in source_files(source)}
    if current != receipt['relay_sources']:
        raise ValueError('Baseline relay source changed')
    text = (source / 'unoq_config_stream.c').read_text()
    anchor = 'if(cpu || send_queue.count)'
    if text.count(anchor) != 1:
        raise ValueError('Private C anchor changed')
    private_c = path.parent / 'unoq_config_stream.c'
    if private_c.read_text() != text.replace(anchor, 'if(true)'):
        raise ValueError('Unexpected private C edit')
    header = ROOT / 'experiments/v20/tcp_partial_fastpath/frame_send_queue.h'
    current.update({'unoq_config_stream.c': digest(private_c), 'frame_send_queue.h': digest(header)})
    if report.get('sources') != current or report.get('header_sha256') != digest(header):
        raise ValueError('Candidate source manifest mismatch')
    if digest(path.parent / 'relay.bin') != report.get('candidate_relay_sha256'):
        raise ValueError('Candidate binary mismatch')
    return dict(report, build_report_sha256=digest(path))


# This program is detached on Q and holds the same global lock as Restablecer.
# No timeout/kill is ever applied to app start or its uploader. The 120 s bound
# starts only at ready; activation/rollback upload duration cannot be bounded.
JOB = r'''import copy,fcntl,hashlib,http.client,json,os,pathlib,re,socket,subprocess,sys,time
folder=pathlib.Path(sys.argv[1]); cfg=json.loads(sys.argv[2]); baseline=cfg['baseline']
errors=[]; candidate=None; owned=False; mutated=False

def state(phase,**values):
 p=folder/'status.tmp'; p.write_text(json.dumps(dict(pid=os.getpid(),state='done' if phase=='done' else 'running',phase=phase,**values)));p.replace(folder/'status.json')
def run(*args): return subprocess.check_output(args,text=True).strip()
def sha(path): return run('sha256sum',path).split()[0]
def inspect(name): return json.loads(run('docker','inspect',name))[0]
def check_fw():
 if sha(baseline['firmware'])!=baseline['identity']['firmware_sha256']: raise RuntimeError('Cached firmware SHA changed')
 for path,expected in cfg['bsp'].items():
  if sha(path)!=expected: raise RuntimeError('BSP SHA changed: '+path)
def reload():
 run('arduino-app-cli','app','stop',baseline['app_root'])
 boot=cfg['boot'];run('gpioset','-c',boot['chip'],'-t0',str(boot['reset_line'])+'=0')
 try: run('gpioset','-c',boot['chip'],'-t0',str(boot['ready_line'])+'=1')
 finally: run('gpioset','-c',boot['chip'],'-t0',str(boot['reset_line'])+'=1')
 run('arduino-app-cli','app','start',baseline['app_root'],'--no-prepare');check_fw()
def policy(info,new=False):
 h=copy.deepcopy(info['HostConfig']);c=copy.deepcopy(info['Config'])
 c.pop('Hostname',None);c.pop('Domainname',None);c['Image']=info['Image']
 if new:
  old=baseline['relay_binary']; replacement=cfg['build']['stage']+'/relay.bin'
  if h.get('Binds') is not None:h['Binds']=[replacement+b[len(old):] if b.startswith(old+':') else b for b in h['Binds']]
  for m in h.get('Mounts') or []:
   if m.get('Source')==old:m['Source']=replacement
 return c,h
def create():
 class Unix(http.client.HTTPConnection):
  def connect(self):
   self.sock=socket.socket(socket.AF_UNIX,socket.SOCK_STREAM);self.sock.connect('/var/run/docker.sock')
 c,h=policy(baseline['relay'],True);c['HostConfig']=h
 conn=Unix('localhost');conn.request('POST','/containers/create?name='+cfg['candidate_name'],json.dumps(c),{'Content-Type':'application/json'})
 response=conn.getresponse();body=response.read();conn.close()
 if response.status!=201:raise RuntimeError('Docker create failed: '+body.decode())
 return json.loads(body)['Id']
lock=open('/tmp/serialmonitor-v20-recovery.lock','a+')
try:
 try: fcntl.flock(lock.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB);owned=True
 except BlockingIOError: state('done',exit_status=75,error='Another remote recovery owns Q');sys.exit(75)
 state('activation')
 if not re.fullmatch('[a-z][a-z0-9_-]{0,63}',cfg['governor']):raise RuntimeError('Invalid captured governor')
 check_fw()
 if inspect(baseline['relay']['Id'])['Id']!=baseline['relay']['Id']: raise RuntimeError('Original relay changed')
 if sha(cfg['build']['stage']+'/relay.bin')!=cfg['build']['candidate_relay_sha256']: raise RuntimeError('Candidate SHA changed')
 for name,expected in cfg['build']['sources'].items():
  if sha(cfg['build']['stage']+'/'+name)!=expected: raise RuntimeError('Staged source changed')
 mutated=True;run('docker','stop','--time','3',baseline['relay']['Id'])
 if inspect(baseline['relay']['Id'])['State']['Running']:raise RuntimeError('Original relay not confirmed stopped')
 reload()
 candidate=create()
 # Compare the immutable execution policy before giving the candidate devices.
 expected_c,expected_h=policy(baseline['relay'],True);actual=inspect(candidate);actual_c,actual_h=policy(actual)
 for key in ('Env','Entrypoint','Cmd','User','WorkingDir','Image'):
  if expected_c.get(key)!=actual_c.get(key):raise RuntimeError('Candidate config differs: '+key)
 for key in ('NetworkMode','ReadonlyRootfs','CapAdd','CapDrop','SecurityOpt','Devices','Binds','Mounts','Privileged','RestartPolicy'):
  if expected_h.get(key)!=actual_h.get(key):raise RuntimeError('Candidate host policy differs: '+key)
 run('docker','start',candidate)
 started=time.monotonic()
 while 'SPI ready: first verified frame' not in subprocess.check_output(['docker','logs',candidate],stderr=subprocess.STDOUT,text=True):
  if time.monotonic()-started>15:raise RuntimeError('Candidate SPI startup timeout')
  if not inspect(candidate)['State']['Running']:raise RuntimeError('Candidate stopped')
  time.sleep(.2)
 ready=time.monotonic();state('ready',candidate_id=candidate,deadline_seconds=120)
 while not (folder/'stop').exists() and time.monotonic()-ready<120:time.sleep(.2)
except BaseException as exc:
 errors.append(repr(exc))
finally:
 if owned:
  state('rollback',candidate_id=candidate)
  if mutated:
   # Each independent safety action is attempted even after another fails.
   try:
    if candidate:run('docker','stop','--time','3',candidate)
   except BaseException as exc:errors.append('stop candidate: '+repr(exc))
   try:
    if candidate and inspect(candidate)['State']['Running']:raise RuntimeError('Candidate not confirmed stopped; no uploader started')
    if inspect(baseline['relay']['Id'])['State']['Running']:run('docker','stop','--time','3',baseline['relay']['Id'])
    if inspect(baseline['relay']['Id'])['State']['Running']:raise RuntimeError('Original relay not confirmed stopped; no uploader started')
    reload()
    if sha(baseline['relay_binary'])!=baseline['identity']['relay_sha256']:raise RuntimeError('Original relay SHA changed')
    if inspect(baseline['relay']['Id'])['Id']!=baseline['relay']['Id']:raise RuntimeError('Original relay ID changed')
    if candidate and inspect(candidate)['State']['Running']:raise RuntimeError('Candidate still running')
    run('docker','start',baseline['relay']['Id'])
    script="import pathlib,re,sys; value=sys.argv[1]; assert re.fullmatch('[a-z][a-z0-9_-]{0,63}',value); p=pathlib.Path('/scope_cpu_governor'); p.write_text(value); assert p.read_text().strip()==value"
    run('docker','exec','--user','0:0',baseline['relay']['Id'],'python3','-c',script,cfg['governor'])
    if pathlib.Path(cfg['governor_path']).read_text().strip()!=cfg['governor']:raise RuntimeError('Governor restore readback differs')
   except BaseException as exc:errors.append('restore original: '+repr(exc))
  state('done',candidate_id=candidate,exit_status=1 if errors else 0,errors=errors)
'''


class TrialBackend(RecoveryBackend):
    def launch_trial(self, baseline, build, folder, token, record=lambda payload:None):
        from monitor.v20.memory_contract import load_contract
        from monitor.v20.q_support.backend import GOVERNOR
        cfg = json.loads((ROOT / 'arduino/v20/unoq.json').read_text())
        payload = dict(baseline=baseline, build=build, boot=cfg['ready_boot'],
                       bsp=load_contract()['bsp_files'], governor_path=GOVERNOR,
                       governor=self.remote('cat', GOVERNOR).strip(),
                       candidate_name='serialmonitor-usb-stream-v20-trial-' + token)
        if not re.fullmatch('[a-z][a-z0-9_-]{0,63}',payload['governor']):
            raise RuntimeError('Invalid captured governor')
        record(payload)  # Persist capture before launch, including ADB uncertainty.
        command = 'mkdir ' + shlex.quote(folder) + ' && nohup ' + shlex.join(
            ['python3', '-u', '-c', JOB, folder, json.dumps(payload)])
        command += ' >' + shlex.quote(folder + '/job.log') + ' 2>&1 </dev/null &'
        self.remote('sh', '-c', command)
        return payload

    def ready(self, folder):
        # App upload is intentionally unbounded; missing status is not permission
        # to launch another uploader. RecoveryBackend.wait owns reconciliation.
        missing = None
        started=time.monotonic();started_wall=time.time();trace=[];last_phase=None
        while True:
            try:
                poll_started=time.monotonic()
                status = json.loads(self.remote('cat', folder + '/status.json'))
                phase=status.get('phase')
                if phase!=last_phase:
                    trace.append(dict(elapsed_seconds=time.monotonic()-started,wall_elapsed_seconds=time.time()-started_wall,phase=phase,
                                      read_seconds=time.monotonic()-poll_started))
                    last_phase=phase
                    if getattr(self,'output_dir',None):
                        atomic_report(Path(self.output_dir)/'ready_trace.json',dict(transitions=trace[-32:]))
            except Exception:
                missing = missing or time.monotonic()
                if time.monotonic() - missing > 15:raise RuntimeError('Remote activation uncertain; preserve pending')
                self.sleep(1);continue
            missing = None
            if status.get('phase') == 'ready':return status
            if status.get('state') == 'done' or status.get('phase') == 'rollback':
                raise RuntimeError('Candidate never became ready: ' + repr(status))
            pid=status.get('pid')
            if status.get('state')!='running' or type(pid) is not int or pid<=1:
                raise RuntimeError('Invalid activation supervisor status; preserve pending')
            self.remote('python3','-c','import os,sys; os.kill(int(sys.argv[1]),0)',pid)
            self.sleep(1)

    def private_identity(self, baseline, build, token, candidate_id):
        from monitor.v20.memory_contract import verify_runner
        from monitor.v20.q_support.backend import _relay_policy_equal
        verify_runner(self.serial, self.runner)
        info = self.inspect('serialmonitor-usb-stream-v20-trial-' + token)
        path = build['stage'] + '/relay.bin'
        # Binds embeds the changed source; normalize before existing policy check.
        import copy
        old = copy.deepcopy(baseline['relay'])
        for host in (old.get('HostConfig', {}),):
            if host.get('Binds') is not None:
                host['Binds'] = [path+b[len(baseline['relay_binary']):] if b.startswith(baseline['relay_binary']+':') else b
                                 for b in host['Binds']]
        if (info['Id'] != candidate_id or not info['State']['Running']
                or self.inspect('serialmonitor-usb-stream-v20')['State']['Running']
                or not _relay_policy_equal(old, info, baseline['relay_binary'], path)
                or self.sha(path) != build['candidate_relay_sha256']
                or self.sha(baseline['firmware']) != baseline['identity']['firmware_sha256']):
            raise RuntimeError('Private candidate binding failed')
        return dict(baseline['identity'], relay_sha256=build['candidate_relay_sha256'])

    def normal_rejection(self):
        from monitor.v20.io.live_connection import installed_identity
        try:installed_identity(self.serial,self.runner)
        except RuntimeError as exc:
            if str(exc)!='Restablecimiento Q pendiente; usar Restablecer Q para reconciliarlo antes de Conectar.':raise
            pending_error=str(exc)
        else:raise RuntimeError('Normal identity accepted active private candidate')
        # Bypass only the pending guard to prove the ordinary identity check
        # rejects the missing production relay, rather than a cloud/ADB error.
        try:installed_identity(self.serial,self.runner,recovery_internal=True)
        except RuntimeError as exc:
            expected='V20 requiere Scope V20 y su relay ya activos; usar Restablecer Q con la adquisición desconectada.'
            if str(exc)!=expected:raise
            return dict(rejected=True,pending_guard=pending_error,relay_missing=str(exc))
        raise RuntimeError('Underlying installed identity accepted private candidate')

    def wait(self, folder):
        try:return super().wait(folder)
        except RemoteJobFailed:
            # A failed experiment can still have completed rollback. Only a
            # durable terminal receipt allows independent physical verification.
            status=json.loads(self.remote('cat',folder+'/status.json'))
            if status.get('state')!='done' or type(status.get('exit_status')) is not int:
                raise RuntimeError('Terminal trial status uncertain; preserve pending')
            return status

    def request_stop(self, folder):
        self.remote('touch', folder + '/stop')

    @contextmanager
    def receiver(self):
        from monitor.v20.q_support.backend import ProductionBackend
        from monitor.v20.q_support.board import Board
        import subprocess
        class BoundedBoard(Board):
            def run(self,*args,capture=False):
                return subprocess.run([self.adb,'-s',self.serial,*args],check=True,text=True,
                    stdout=subprocess.PIPE if capture else None,timeout=10)
        board = BoundedBoard(json.loads((ROOT / 'arduino/v20/unoq.json').read_text()))
        board.serial = self.serial
        with ProductionBackend({}, board=board)._receiver() as receiver:yield receiver

    def restore_governor(self, baseline, value):
        if not re.fullmatch('[a-z][a-z0-9_-]{0,63}',value):raise RuntimeError('Invalid captured governor')
        script="import pathlib,re,sys; value=sys.argv[1]; assert re.fullmatch('[a-z][a-z0-9_-]{0,63}',value); p=pathlib.Path('/scope_cpu_governor'); p.write_text(value); assert p.read_text().strip()==value"
        self.remote('docker','exec','--user','0:0',baseline['relay']['Id'],'python3','-c',script,value)

    def governor(self):
        from monitor.v20.q_support.backend import GOVERNOR
        return self.remote('cat',GOVERNOR).strip()

    def original_identity(self):
        from monitor.v20.io.live_connection import installed_identity
        return installed_identity(self.serial, self.runner, recovery_internal=True)


def strict_screen(receiver, config, seconds, *, monotonic=time.monotonic):
    from math import ceil
    from tools.relay_wire_metrics_v19 import WireMetrics
    from tools.private_v20_pair import reserve_screen
    receiver.configure(config)
    if receiver.config_applied is None or receiver.config != config:
        raise RuntimeError('Configuration not confirmed')
    metrics=WireMetrics(config.bits,config.rate,config.period,config.node_pairs,config.channels)
    read=receiver.connection.read
    def measured_read():
        data=read();metrics.feed(data);return data
    required=ceil(config.actual_rate*seconds)
    before=receiver.decoder.pairs;started=monotonic()
    receiver.connection.read=measured_read
    try:
        while monotonic()-started<seconds or receiver.decoder.pairs-before<required:
            receiver.pump()
            if monotonic()-started>seconds+2:
                raise RuntimeError('Screen quantity/duration deadline exceeded')
    finally:receiver.connection.read=read
    elapsed=monotonic()-started;samples=receiver.decoder.pairs-before
    status=receiver.decoder.status or {};result=metrics.report()
    result.update(elapsed_seconds=elapsed,validated_samples=samples,required_samples=required,
                  duration_pass=elapsed>=seconds,quantity_pass=samples>=required,
                  dropped=status.get('dropped'),fatal=status.get('fatal'),
                  queue_capacity=(config._native or {}).get('queue_slots',4),
                  applied_request_id=receiver.config_applied.request_id,applied_epoch=receiver.config_applied.epoch)
    result['private_reserve']=reserve_screen(result['all'],result['queue_capacity'])
    result['integrity_pass']=bool(result['duration_pass'] and result['quantity_pass']
                                 and status.get('dropped')==0 and status.get('fatal')==0)
    if not result['integrity_pass']:raise RuntimeError('Screen integrity/quantity failed: '+repr(result))
    return result


RADIO_ASSERTIONS = ('radio_playing_40k','radio_stop_confirmed','radio_progress',
                    'radio_hold_completed','shutdown_confirmed','worker_released',
                    'radio_generator_panel_visible')


def radio_result(gui, wire, returncode, *, queue_capacity=None):
    from tools.private_v20_pair import reserve_screen
    from monitor.v20.receiver.unoq_acquisition import Configuration
    assertions=gui.get('assertions',{})
    playing=wire.get('radio_playing',{})
    integrity=bool(returncode==0 and gui.get('errors')==[] and
        all(assertions.get(name) is True for name in RADIO_ASSERTIONS) and
        gui.get('radio_hold_seconds',0)>=20 and gui.get('radio_played_samples',0)>0 and
        wire.get('native_counters_expected') is True and playing.get('frames',0)>0 and
        playing.get('samples',0)>0 and playing.get('send_nodes',0)>0 and wire.get('epoch_count',0)>0)
    return dict(integrity_pass=integrity,gui=gui,wire=wire,
        required_assertions=list(RADIO_ASSERTIONS),
        wire_integrity_note='WireMetrics rejects dropped/fatal/invalid native frames during feed; nonempty native PLAYING frames required.',
        exposure_observed=bool(gui.get('display',{}).get('exposed') or
            any(s.get('exposed') for s in gui.get('stages',[]))),
        private_reserve=reserve_screen(playing,queue_capacity if queue_capacity is not None else Configuration(8,2000000)._native['queue_slots']))


def radio_screen(serial, build_path, build, baseline, token, candidate_id, output):
    from tools.gui_tcp_partial_v20 import ENV,SHA_ENV
    binding=output/'trial_binding.json'
    atomic_report(binding,dict(version=20,private=True,promoted=False,serial=serial,
        owner_pid=os.getpid(),build_path=str(Path(build_path).resolve()),build=build,
        baseline=baseline,token=token,candidate_id=candidate_id))
    env=dict(os.environ,**{ENV:str(binding.resolve()),SHA_ENV:digest(binding)})
    command=[sys.executable,str(ROOT/'tools/gui_tcp_partial_v20.py'),'--trial-binding',str(binding.resolve()),
        '--serial',serial,'--output',str((output/'gui.json').resolve()),'--bits','8','--rate','2000000',
        '--frequency-khz','710','--duration','40','--hold-radio-seconds','20','--no-retune']
    atomic_report(output/'gui_command.json',dict(command=command,deadline_seconds=90,binding_sha256=digest(binding)))
    timed_out=False
    with (output/'gui.log').open('w') as log:
        process=subprocess.Popen(command,env=env,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
        try:process.wait(timeout=80)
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
    result=radio_result(gui,wire,process.returncode)
    result.update(returncode=process.returncode,timed_out=timed_out)
    result['integrity_pass']=result['integrity_pass'] and not timed_out
    return result


def trial(serial, build_path, output, *, backend=None, owner=None, validate=validate_build, radio=False):
    from monitor.v20.board_owner import board_owner
    from monitor.v20.io.receiver_lifecycle import ReceiverLifecycle
    from monitor.v20.receiver.unoq_acquisition import Configuration
    from monitor.v20.receiver.unoq_wav import State
    backend = backend or TrialBackend(serial)
    owner = owner or board_owner
    output = Path(output);output.mkdir(parents=True, exist_ok=False)
    report = dict(version=20, private=True, promoted=False, ok=False, cases=[],radio=radio)
    save = lambda: atomic_report(output / 'report.json', report)
    marker = pending_path(serial);baseline=None;snapshot=None
    previous_signals={sig:signal.getsignal(sig) for sig in (signal.SIGINT,signal.SIGTERM)}
    try:
        build = validate(build_path, serial)  # MUST precede owner/preflight/remote.
        report['build_report_sha256'] = build['build_report_sha256'];save()
        journal = ReceiverLifecycle.prepare_journal(output / 'sessions')
        with owner(serial, 'private bounded V20 TCP relay trial'):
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
                                       relay_id=baseline['relay']['Id'],action='private_tcp_trial',snapshot=snapshot.to_dict()))
            save()
            try:
                def record_payload(payload):
                    report['launch_payload']=payload;save()
                backend.launch_trial(baseline, build, folder, token, record_payload)
                ready = backend.ready(folder);report['ready']=ready;save()
                identity = backend.private_identity(baseline,build,token,ready['candidate_id'])
                report['private_identity']=identity
                report['normal_identity_rejection']=backend.normal_rejection();save()
                if radio:
                    case=dict(bits=8,rate=2000000,a0_rate=40000,seconds=20,scenario='native_gui_radio_a0')
                    report['cases'].append(case);save()
                    case['metrics']=radio_screen(serial,build_path,build,baseline,token,ready['candidate_id'],output);save()
                    if not case['metrics']['integrity_pass']:raise RuntimeError('Native GUI RADIO/A0 trial failed')
                else:
                    with backend.receiver() as receiver:
                        for bits,rate,seconds in ((14,40000,10),(8,2000000,20)):
                            case=dict(bits=bits,rate=rate,seconds=seconds);report['cases'].append(case);save()
                            case['metrics']=strict_screen(receiver,Configuration(bits,rate),seconds);save()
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
                report['restored']=True
                marker.unlink()
            report['ok']=bool(report.get('remote_terminal',{}).get('exit_status')==0
                and report.get('restored') and report.get('normal_identity_rejection',{}).get('rejected')
                and len(report['cases'])==(1 if radio else 2) and all(c.get('metrics',{}).get('integrity_pass') is True for c in report['cases']))
    except BaseException as exc:
        report['error']=repr(exc)
    finally:
        if __import__('threading').current_thread() is __import__('threading').main_thread():
            for sig,handler in previous_signals.items():signal.signal(sig,handler)
        report['pending']=marker.exists();save()
    return report


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--serial',required=True);parser.add_argument('--build-report',required=True,type=Path)
    parser.add_argument('--output',required=True,type=Path)
    parser.add_argument('--radio',action='store_true',help='Bounded native GUI RADIO/A0 at ADC8/2M, DAC40k, 20s confirmed hold')
    args=parser.parse_args()
    if not args.output.resolve().is_relative_to(ROOT/'diagnosticos/resultados_v20'):
        parser.error('Output must be a new diagnosticos/resultados_v20 directory')
    # Cancellation unwinds to the durable stop/wait/restore path.
    def cancel(*_):raise KeyboardInterrupt('Trial cancelled; remote rollback remains owned')
    for sig in (signal.SIGINT,signal.SIGTERM):signal.signal(sig,cancel)
    report=trial(args.serial,args.build_report,args.output,radio=args.radio)
    print(json.dumps(dict(ok=report['ok'],pending=report['pending'],error=report.get('error'))))
    return 0 if report['ok'] else 1

if __name__=='__main__':raise SystemExit(main())

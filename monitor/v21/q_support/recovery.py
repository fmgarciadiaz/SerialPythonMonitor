"""Explicit restart of the receipt-verified private V21 pair, never an update.

The app launcher compiles/uploads existing sources. Its durable remote job must
finish before releasing the board lock; an interrupted host reconciles the same
job on retry. An uncertain launch blocks connection and another upload.
"""
import argparse
import json
import os
import re
from pathlib import Path
import shlex
import tempfile
import time
import uuid

from monitor.v21.q_support.board_owner import board_owner
from monitor.v21.q_support.prepare import atomic_report
from monitor.v21.q_support.working_pair import (
    ROOT, RECEIPT, board_key, previous_user_receipt_path, read_receipt, user_receipt_path, working_identity,
)
from monitor.v21.receiver.unoq_usb import adb

RELAY = 'serialmonitor-usb-stream-v21'


class RemoteJobFailed(RuntimeError):
    pass


def pending_path(serial):
    key = board_key(serial)
    path = user_receipt_path(serial).with_name('pending_recovery.json')
    if hasattr(os, 'getuid'):
        legacy = Path(tempfile.gettempdir()) / f'serialmonitor-v21-recovery-{os.getuid()}-{key}.json'
        if legacy.exists():
            return legacy
    previous = previous_user_receipt_path(serial)
    if previous is not None and previous.with_name(path.name).exists():
        return previous.with_name(path.name)
    return path


def assert_no_pending(serial):
    if install_pending_path(serial).exists():
        raise RuntimeError('Instalación V21 pendiente; usar Restablecer Q antes de Conectar.')
    if pending_path(serial).exists():
        raise RuntimeError('Restablecimiento Q pendiente; usar Restablecer Q para reconciliarlo antes de Conectar.')


def install_pending_path(serial):
    legacy = RECEIPT.parent / f'pending_install_{board_key(serial)}.json'
    if legacy.exists():
        return legacy
    previous = previous_user_receipt_path(serial)
    if previous is not None and previous.with_name('pending_install.json').exists():
        return previous.with_name('pending_install.json')
    return user_receipt_path(serial).with_name('pending_install.json')


def reconcile_install(backend):
    """Publish the receipt selected by a terminal remote installation state."""
    marker = install_pending_path(backend.serial)
    pending = json.loads(marker.read_text())
    folder = pending['folder']
    if pending.get('serial') != backend.serial or not re.fullmatch(r'/tmp/v21-install\.[A-Za-z0-9]+', folder):
        raise RuntimeError('Marcador de instalación V21 inválido.')
    raw = backend.remote('cat', folder + '/status.json')
    phase = json.loads(raw).get('phase')
    if phase not in ('committed', 'restored'):
        raise RuntimeError('Instalación V21 todavía en curso: '+str(phase))
    receipt = pending['candidate' if phase == 'committed' else 'previous']
    baseline = backend.preflight(receipt)
    atomic_report(user_receipt_path(backend.serial), receipt)
    marker.unlink()
    return baseline


# Runs entirely on Q. Persist terminal status even when upload fails. No shell
# command is reconstructed from untrusted output; paths/IDs passed as arguments.
JOB = '''import fcntl,json,os,pathlib,subprocess,sys
folder=pathlib.Path(sys.argv[1]); app=sys.argv[2]; relay=sys.argv[3]; boot=json.loads(sys.argv[4])
def state(**values):
 p=folder/'status.tmp'; p.write_text(json.dumps(dict(pid=os.getpid(),**values))); p.replace(folder/'status.json')
def run(*args): subprocess.run(args,check=True)
lock=open('/tmp/serialmonitor-v21-recovery.lock','a+')
try: fcntl.flock(lock.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
except BlockingIOError:
 state(state='done',exit_status=75,error='Another remote recovery owns Q')
 sys.exit(75)
state(state='running')
try:
 run('docker','stop','--time','3',relay)
 run('arduino-app-cli','app','stop',app)
 run('gpioset','-c',boot['chip'],'-t0',str(boot['reset_line'])+'=0')
 try: run('gpioset','-c',boot['chip'],'-t0',str(boot['ready_line'])+'=1')
 finally: run('gpioset','-c',boot['chip'],'-t0',str(boot['reset_line'])+'=1')
 run('arduino-app-cli','app','start',app,'--no-prepare')
 state(state='done',exit_status=0)
except BaseException as exc:
 state(state='done',exit_status=1,error=repr(exc))
 raise
'''


class RecoveryBackend:
    def __init__(self, serial, *, runner=adb, verifier=working_identity, progress=print,
                 sleep=time.sleep):
        self.serial, self.runner, self.verifier = serial, runner, verifier
        self.progress, self.sleep = progress, sleep

    def remote(self, *args):
        return self.runner('-s', self.serial, 'shell', shlex.join(map(str, args)))

    def inspect(self, name):
        values = json.loads(self.remote('docker', 'inspect', name))
        if len(values) != 1 or values[0].get('Name', '').lstrip('/') != name:
            raise RuntimeError('Contenedor ambiguo: ' + name)
        return values[0]

    def sha(self, path):
        return self.remote('sha256sum', path).split()[0]

    def preflight(self, receipt=None):
        if receipt is None:
            if install_pending_path(self.serial).exists():
                raise RuntimeError('Instalación V21 pendiente; usar Restablecer Q antes de operar la placa.')
            receipt = read_receipt(self.serial)
        from monitor.v21.io.live_connection import accepted_identity
        expected = dict(board_serial=self.serial, app=receipt['app'], **accepted_identity(receipt))
        app = self.inspect(expected['app'])
        relay = self.inspect(RELAY)
        running = self.remote('docker', 'ps', '--format', '{{.Names}}').splitlines()
        if any(n.startswith('serialmonitor-usb-stream-') and n != RELAY for n in running):
            raise RuntimeError('Otro relay activo; finalizar su ensayo antes de Restablecer Q')
        if any(n.startswith('scope-') and n.endswith('-main-1') and n != expected['app'] for n in running):
            raise RuntimeError('Otra Scope activa; no se restablecerá el Q')
        apps = json.loads(self.remote('arduino-app-cli', 'app', 'list', '--format', 'json')).get('apps', [])
        if any(a.get('status') == 'running' and a.get('name') != 'Scope V21' for a in apps):
            raise RuntimeError('Otra app activa; no se restablecerá el Q')
        if 'ESTAB' in self.remote('ss', '-tn', 'sport', '=', ':8766'):
            raise RuntimeError('Otro lector TCP activo; cerrar adquisición antes de Restablecer Q')
        root = '/home/arduino/ArduinoApps/' + expected['app'].removesuffix('-main-1')
        labels = app.get('Config', {}).get('Labels') or {}
        if labels.get('com.docker.compose.project.working_dir') != root + '/.cache':
            raise RuntimeError('Ruta de app distinta del recibo')
        mounts = [m['Source'] for m in relay.get('Mounts', []) if m.get('Destination') == '/work/unoq_stream']
        if len(mounts) != 1 or not mounts[0].startswith('/home/arduino/.cache/serialmonitor/'):
            raise RuntimeError('Ruta del relay inválida')
        # Read-only source manifest; no helper is uploaded and no source touched.
        script = '''import hashlib,json,pathlib,sys
r=pathlib.Path(sys.argv[1]); excluded={'.git','.cache','__pycache__','data','.venv'}
paths=[p for p in r.rglob('*') if not any(x in excluded for x in p.relative_to(r).parts) and p.name!='.DS_Store' and p.suffix!='.pyc']
if any(p.is_symlink() for p in paths): raise RuntimeError('Source symlink')
print(json.dumps({p.relative_to(r).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in paths if p.is_file()}))'''
        sources = json.loads(self.remote('python3', '-c', script, root))
        if sources != receipt['sources']:
            raise RuntimeError('Fuentes remotas distintas del recibo V21')
        firmware = root + '/.cache/sketch/sketch.ino.bin'
        if self.sha(firmware) != expected['firmware_sha256'] or self.sha(mounts[0]) != expected['relay_sha256']:
            raise RuntimeError('Binarios instalados distintos del recibo V21')
        return dict(identity=expected, app_root=root, firmware=firmware,
                    relay_binary=mounts[0], app=app, relay=relay)

    def evidence(self, baseline):
        logs = {}
        for name, info in (('app', baseline['app']), ('relay', baseline['relay'])):
            try:
                command = 'docker logs --tail 200 ' + shlex.quote(info['Id']) + ' 2>&1'
                logs[name] = self.remote('sh', '-c', command)
            except RuntimeError as exc:
                # A damaged Docker log is diagnostic evidence, not a recovery prerequisite.
                logs[name] = {'read_error': str(exc)[-2048:]}
        return logs

    def launch(self, baseline, folder):
        cfg = json.loads((ROOT / 'arduino/v21/unoq.json').read_text())
        args = ['python3', '-u', '-c', JOB, folder, baseline['app_root'], baseline['relay']['Id'], json.dumps(cfg['ready_boot'])]
        # Launch uncertainty is retained locally; never assume ADB timeout means
        # the remote uploader stopped. The unique folder is never reused.
        command = 'mkdir ' + shlex.quote(folder) + ' && nohup ' + shlex.join(args)
        command += ' >' + shlex.quote(folder + '/job.log') + ' 2>&1 </dev/null &'
        self.remote('sh', '-c', command)

    def wait(self, folder):
        last = 0
        missing_since = None
        while True:
            try:
                status = json.loads(self.remote('cat', folder + '/status.json'))
            except Exception as exc:
                # A lost status cannot prove the uploader is gone. Preserve the
                # pending marker; retry reconciles instead of starting a job.
                if missing_since is None:
                    missing_since = time.monotonic()
                if time.monotonic() - missing_since >= 15:
                    raise RuntimeError('Estado remoto incierto durante 15 s; recuperación pendiente, reintentar Restablecer Q') from exc
                if time.monotonic() - last > 30:
                    self.progress('Estado remoto pendiente; esperando sin iniciar otra carga…', flush=True)
                    last = time.monotonic()
                self.sleep(1)
                continue
            missing_since = None
            if status.get('state') == 'done':
                if status.get('exit_status') == 75:
                    raise RuntimeError('Otra recuperación remota activa; conservar pendiente')
                if status.get('exit_status') != 0:
                    raise RemoteJobFailed('Carga remota falló: ' + status.get('error', 'ver job.log'))
                return status
            if status.get('state') != 'running':
                raise RuntimeError('Estado remoto inválido; recuperación pendiente')
            pid = status.get('pid')
            if type(pid) is not int or pid <= 1:
                raise RuntimeError('PID remoto inválido; recuperación pendiente')
            # A stale running receipt is not proof of a live uploader.
            probe = 'import os,sys; os.kill(int(sys.argv[1]),0); print("alive")'
            try:
                self.remote('python3', '-c', probe, pid)
            except Exception as exc:
                # Completion can race the liveness probe. Trust only a fresh
                # terminal receipt; a vanished PID alone remains uncertain.
                try:
                    terminal=json.loads(self.remote('cat',folder+'/status.json'))
                except Exception:
                    terminal={}
                if terminal.get('state')=='done':
                    if terminal.get('exit_status')==75:
                        raise RuntimeError('Otra recuperación remota activa; conservar pendiente') from exc
                    if terminal.get('exit_status')==0:
                        return terminal
                    raise RemoteJobFailed('Carga remota falló: '+terminal.get('error','ver job.log')) from exc
                raise RuntimeError('Proceso remoto no confirmado; conservar pendiente y reconciliar') from exc
            if time.monotonic() - last > 30:
                self.progress('Recargando misma pareja; esperando compilación/carga remota…', flush=True)
                last = time.monotonic()
            self.sleep(1)

    def finish(self, baseline):
        if self.sha(baseline['firmware']) != baseline['identity']['firmware_sha256']:
            raise RuntimeError('El launcher cambió el BIN; relay permanece detenido')
        if self.sha(baseline['relay_binary']) != baseline['identity']['relay_sha256']:
            raise RuntimeError('El binario relay cambió; no se inicia')
        if self.inspect(RELAY)['Id'] != baseline['relay']['Id']:
            raise RuntimeError('Identidad de contenedor relay cambió')
        self.remote('docker', 'start', baseline['relay']['Id'])
        from monitor.v21.io.live_connection import installed_identity
        # Only this internal verification bypasses the pending guard.
        identity = installed_identity(self.serial, self.runner, recovery_internal=True)
        if identity != baseline['identity']:
            raise RuntimeError('Identidad final diferente')
        result = self.safe_profile(identity)
        if installed_identity(self.serial, self.runner, recovery_internal=True) != identity:
            raise RuntimeError('Identidad cambió durante los 10 segundos de verificación')
        return result

    def safe_profile(self, identity):
        from monitor.v21.q_support.backend import ProductionBackend
        from monitor.v21.q_support.board import Board
        from monitor.v21.io.receiver_lifecycle import ReceiverLifecycle
        from monitor.v21.io.device_snapshot import DeviceIdentity, DeviceSnapshot
        from monitor.v21.receiver.unoq_acquisition import Configuration
        from monitor.v21.receiver.unoq_generator import GeneratorConfig
        from monitor.v21.receiver.unoq_wav import State
        cfg = json.loads((ROOT / 'arduino/v21/unoq.json').read_text())
        class QueryBoard(Board):
            def run(self, *args, capture=False):
                import subprocess
                return subprocess.run([self.adb, '-s', self.serial, *args], check=True,
                                      text=True, stdout=subprocess.PIPE if capture else None,
                                      timeout=10)
        board = QueryBoard(cfg, serial=self.serial)
        backend = ProductionBackend({}, board=board)
        with backend._receiver() as receiver:
            lifecycle = ReceiverLifecycle(receiver, identity)
            safe = Configuration(14, 40000)
            lifecycle.snapshot = DeviceSnapshot(DeviceIdentity(**identity), safe.bits,
                                                safe.request_period, GeneratorConfig(enabled=0))
            result = lifecycle.restore(10)
            if not result['hardware_restored'] or receiver.wav_status.state != State.IDLE:
                raise RuntimeError('Perfil seguro/continuidad no confirmado: ' + repr(result))
            # Decoder raises ProtocolError on every CRC failure; restore cannot
            # succeed after a CRC error. The profile is deliberately new.
            return dict(profile=lifecycle.snapshot.to_dict(), wav='IDLE', crc_errors=0,
                        **result)


def recover(serial, report_path, *, backend=None):
    backend = backend or RecoveryBackend(serial)
    report = dict(version=21, action='restart_same_working_pair', ok=False,
                  recompiles_uploads_existing_sources=True, restores_failed_profile=False)
    marker = pending_path(serial)
    try:
        with board_owner(serial, 'Arduscopio Q: Restablecer Q'):
            if install_pending_path(serial).exists():
                reconcile_install(backend)
                report['install_reconciled'] = True
            if marker.exists():
                pending = json.loads(marker.read_text())
                token = pending.get('token', '')
                if (len(token) != 32 or any(c not in '0123456789abcdef' for c in token)
                        or pending.get('serial') != serial):
                    raise RuntimeError('Marcador de recuperación inválido; no se iniciará otra carga')
                folder = '/tmp/serialmonitor-v21-recovery-' + token
                report['reconciled'] = True
                report['job'] = folder
                backend.wait(folder)
                baseline = backend.preflight()
                if baseline['identity'] != pending['identity'] or baseline['relay']['Id'] != pending['relay_id']:
                    raise RuntimeError('Pareja cambió durante recuperación pendiente')
            else:
                baseline = backend.preflight()
                from monitor.v21.memory_contract import verify_runner
                verify_runner(serial, backend.runner)
                report.update(baseline=baseline, before_logs=backend.evidence(baseline))
                atomic_report(report_path, report)  # Evidence precedes reset.
                token = uuid.uuid4().hex
                folder = '/tmp/serialmonitor-v21-recovery-' + token
                pending = dict(token=token, serial=serial, identity=baseline['identity'], relay_id=baseline['relay']['Id'])
                atomic_report(marker, pending)  # Persist BEFORE remote launch.
                report['job'] = folder
                backend.launch(baseline, folder)
                backend.sleep(.3)
                backend.wait(folder)
            report['verification'] = backend.finish(baseline)
            report['ok'] = True
            marker.unlink()
    except RemoteJobFailed as exc:
        # A private trial must retain its snapshot until physical restoration
        # has been verified, even when its remote supervisor has finished.
        private_trial = False
        if marker.exists():
            try:
                private_trial = json.loads(marker.read_text()).get('action') == 'private_tcp_trial'
            except (ValueError, OSError):
                private_trial = True
        if not private_trial:
            marker.unlink(missing_ok=True)
        report.update(error=str(exc), pending=marker.exists(), remote_job_finished=True)
    except Exception as exc:
        report.update(error=str(exc), pending=marker.exists())
    atomic_report(report_path, report)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--serial', required=True)
    parser.add_argument('--report', type=Path, required=True)
    args = parser.parse_args()
    result = recover(args.serial, args.report)
    print('Q restablecido en perfil seguro; pulsar Conectar' if result['ok'] else 'Error: ' + result['error'], flush=True)
    return 0 if result['ok'] else 1


if __name__ == '__main__':
    raise SystemExit(main())

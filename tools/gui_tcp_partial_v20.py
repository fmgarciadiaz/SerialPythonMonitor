"""Private child connection bound to one active, parent-owned relay trial."""
from contextlib import contextmanager
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:sys.path.insert(0,str(ROOT))
ENV = 'ARDUSCOPIO_TCP_TRIAL_BINDING'
SHA_ENV = ENV + '_SHA256'


def load_binding(serial):
    from tools.trial_tcp_partial_v20 import digest, validate_build, pending_path
    path=Path(os.environ[ENV]).resolve()
    if not path.is_relative_to(ROOT/'diagnosticos/resultados_v20'):
        raise ValueError('Trial diagnostic binding required')
    if digest(path)!=os.environ[SHA_ENV]:raise ValueError('Trial binding changed')
    binding=json.loads(path.read_text())
    if (binding.get('version')!=20 or binding.get('private') is not True or
            binding.get('promoted') is not False or binding.get('serial')!=serial):
        raise ValueError('Invalid private trial binding')
    os.kill(binding['owner_pid'],0)
    pending=json.loads(pending_path(serial).read_text())
    if (pending.get('token')!=binding['token'] or pending.get('identity')!=binding['baseline']['identity']
            or pending.get('action')!='private_tcp_trial'):
        raise ValueError('Trial no longer owns pending recovery')
    build=validate_build(binding['build_path'],serial)
    if build!=binding['build']:raise ValueError('Trial build changed')
    # This child deliberately shares the parent's lease, never acquires a new one.
    key=hashlib.sha256(str(serial).encode()).hexdigest()[:20]
    lock_path=Path(tempfile.gettempdir())/f'serialmonitor-q-{os.getuid()}-{key}.lock'
    with lock_path.open('r+') as lock:
        try:fcntl.flock(lock.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:pass
        else:
            fcntl.flock(lock.fileno(),fcntl.LOCK_UN)
            raise ValueError('Trial parent no longer owns board')
        lock.seek(0)
        if not lock.read().startswith(f"PID {binding['owner_pid']} · "):
            raise ValueError('Board owner differs from trial parent')
    return binding


@contextmanager
def connection(serial):
    from tools.trial_tcp_partial_v20 import TrialBackend
    from tools.relay_wire_metrics_v19 import observe_connection,set_metrics_profile
    from monitor.v20.receiver.unoq_acquisition import Configuration
    from monitor.v20.receiver.unoq_config_receiver import OutputReceiver
    binding=load_binding(serial);backend=TrialBackend(serial)
    def verify():
        load_binding(serial)
        return backend.private_identity(binding['baseline'],binding['build'],binding['token'],binding['candidate_id'])
    identity=verify();backend.normal_rejection()
    set_metrics_profile(8,2000000,configuration=Configuration)
    with backend.receiver() as receiver:
        connected=receiver.connection;connected.identity=identity
        original=connected.read
        def read():
            os.kill(binding['owner_pid'],0)
            return original()
        connected.read=read
        try:
            with observe_connection(connected,Path(os.environ[ENV]).parent/'wire_metrics.json',
                    receiver_class=OutputReceiver,configuration=Configuration):
                yield connected
        finally:
            connected.read=original
    verify()


def main():
    parser=argparse.ArgumentParser(add_help=False)
    parser.add_argument('--trial-binding',required=True,type=Path)
    args,remaining=parser.parse_known_args()
    os.environ[ENV]=str(args.trial_binding.resolve())
    # Parent supplied immutable SHA, never accept a replacement computed here.
    from monitor.v20.io import receiver_process
    from monitor.v20 import app as app_module
    from tools.gui_private_v20 import enable_internal_2m,enable_internal_audio_2m
    original=receiver_process.ReceiverProcess
    from tools.gui_tcp_partial_v20 import connection as child_connection
    class TrialReceiver(original):
        def __init__(self,*values,**options):
            options.update(connection_factory=child_connection,capture_lifecycle=True,recovery_seconds=10,
                snapshot_dir=str(args.trial_binding.resolve().parent/'gui_sessions'))
            super().__init__(*values,**options)
    receiver_process.ReceiverProcess=TrialReceiver
    restore_rate=enable_internal_2m(app_module,8,2000000)
    restore_audio=enable_internal_audio_2m()
    try:
        sys.argv=[str(ROOT/'tools/gui_live_smoke_v20.py'),*remaining]
        from tools.gui_live_smoke_v20 import main as smoke
        return smoke()
    finally:
        restore_audio();restore_rate();receiver_process.ReceiverProcess=original


if __name__=='__main__':raise SystemExit(main())

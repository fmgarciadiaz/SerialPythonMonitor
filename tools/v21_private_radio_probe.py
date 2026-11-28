"""Private exact-identity radio timing probe; normal V21 audio path."""
from contextlib import contextmanager
from pathlib import Path
import os
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))

@contextmanager
def connection(serial):
    from monitor.v21.io.live_connection import installed_connection
    from monitor.v21.receiver.unoq_acquisition import Configuration
    from monitor.v21.receiver.unoq_config_receiver import OutputReceiver
    from tools.relay_wire_metrics_v19 import observe_connection,set_metrics_profile
    set_metrics_profile(int(os.environ.get('V21_PRIVATE_BITS','8')),int(os.environ.get('V21_PRIVATE_RATE','2388059')),configuration=Configuration)
    import json
    from monitor.v21.io.live_connection import installed_identity
    expected=json.loads(Path(os.environ['V21_PRIVATE_PAIR']).read_text())
    def identity(device):
        actual=installed_identity(device,require_accepted=False)
        if actual!=expected:raise RuntimeError('Private candidate identity differs')
        return actual
    with installed_connection(serial,identity=identity) as connected:
        with observe_connection(connected,Path(os.environ['V21_RADIO_WIRE_REPORT']),
                receiver_class=OutputReceiver,configuration=Configuration):
            yield connected

def main():
    # The factory is importable in the receiver child; argv stays with smoke.
    output=Path(sys.argv[sys.argv.index('--output')+1])
    os.environ['V21_PRIVATE_RATE']=sys.argv[sys.argv.index('--rate')+1] if '--rate' in sys.argv else '2388059'
    os.environ['V21_PRIVATE_BITS']=sys.argv[sys.argv.index('--bits')+1] if '--bits' in sys.argv else '8'
    os.environ['V21_RADIO_WIRE_REPORT']=str(output.with_suffix('.wire.json'))
    from monitor.v21.io import receiver_process
    original=receiver_process.ReceiverProcess
    class Observed(original):
        def __init__(self,*args,**kwargs):
            from tools.v21_private_radio_probe import connection as factory
            kwargs.update(connection_factory=factory,capture_lifecycle=True,recovery_seconds=10)
            super().__init__(*args,**kwargs)
    receiver_process.ReceiverProcess=Observed
    try:
        from tools.gui_live_smoke_v21 import main as smoke
        return smoke()
    finally:receiver_process.ReceiverProcess=original

if __name__=='__main__':raise SystemExit(main())

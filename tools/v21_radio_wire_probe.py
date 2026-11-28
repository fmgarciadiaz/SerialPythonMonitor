"""Short real RADIO probe with native queue counters; installed V21 only."""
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
    set_metrics_profile(int(os.environ.get('V21_PROBE_BITS','8')),
                        int(os.environ.get('V21_PROBE_RATE','2388059')),
                        configuration=Configuration)
    with installed_connection(serial) as connected:
        with observe_connection(connected,Path(os.environ['V21_RADIO_WIRE_REPORT']),
                receiver_class=OutputReceiver,configuration=Configuration):
            yield connected

def main():
    # The factory is importable in the receiver child; argv stays with smoke.
    output=Path(sys.argv[sys.argv.index('--output')+1])
    for option, key, default in (('--bits','V21_PROBE_BITS','8'),('--rate','V21_PROBE_RATE','2388059')):
        os.environ[key]=sys.argv[sys.argv.index(option)+1] if option in sys.argv else default
    os.environ['V21_RADIO_WIRE_REPORT']=str(output.with_suffix('.wire.json'))
    from monitor.v21.io import receiver_process
    original=receiver_process.ReceiverProcess
    class Observed(original):
        def __init__(self,*args,**kwargs):
            from tools.v21_radio_wire_probe import connection as factory
            kwargs.update(connection_factory=factory,capture_lifecycle=True,recovery_seconds=10)
            super().__init__(*args,**kwargs)
    receiver_process.ReceiverProcess=Observed
    try:
        from tools.gui_live_smoke_v21 import main as smoke
        return smoke()
    finally:receiver_process.ReceiverProcess=original

if __name__=='__main__':raise SystemExit(main())

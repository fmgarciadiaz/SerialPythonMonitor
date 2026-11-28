"""Explicit private binding and pacing for the combined V21 trial only."""
from contextlib import contextmanager
from pathlib import Path
import os
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))

def queue40_configuration(bits,encoded,base):
    from dataclasses import replace
    config=base(bits,encoded)
    if (config.bits,config.channels,config.period,config.node_pairs)==(8,1,67,3488):
        config=replace(config)
        object.__setattr__(config,'_native',dict(config._native,queue_slots=40))
    return config

@contextmanager
def connection(serial):
    from monitor.v21.io.live_connection import installed_connection
    from monitor.v21.receiver.unoq_acquisition import Configuration
    from monitor.v21.receiver.unoq_config_receiver import OutputReceiver
    from tools.relay_wire_metrics_v19 import observe_connection,set_metrics_profile
    set_metrics_profile(8,2388059,configuration=Configuration)
    import json
    from monitor.v21.io.live_connection import installed_identity
    binding=json.loads(Path(os.environ['V21_COMBINED_BINDING']).read_text())
    def identity(device):
        actual=installed_identity(device,require_accepted=False)
        if actual!=binding:raise RuntimeError('Private combined pair identity differs')
        return actual
    with installed_connection(serial,identity=identity) as connected:
        with observe_connection(connected,Path(os.environ['V21_RADIO_WIRE_REPORT']),
                receiver_class=OutputReceiver,configuration=Configuration):
            # The private queue40 pair changes a protocol metric bound. Keep
            # product profiles/guards untouched and bind this decoder override
            # to the exact private identity verified above.
            from monitor.v21.receiver import unoq_config_decoder as decoder
            original_wire=decoder._wire_configuration
            def private_wire(bits,encoded):
                return queue40_configuration(bits,encoded,original_wire)
            decoder._wire_configuration=private_wire
            from contextlib import ExitStack
            try:
                with ExitStack() as stack:
                    if os.environ.get('V21_COMBINED_PCM12')=='1':
                        from experiments.v21.pcm12.host import binding as pcm_binding
                        stack.enter_context(pcm_binding())
                    yield connected
            finally:decoder._wire_configuration=original_wire

def main():
    # The factory is importable in the receiver child; argv stays with smoke.
    output=Path(sys.argv[sys.argv.index('--output')+1])
    os.environ['V21_RADIO_WIRE_REPORT']=str(output.with_suffix('.wire.json'))
    from monitor.v21.io import receiver_process
    original=receiver_process.ReceiverProcess
    class Observed(original):
        def __init__(self,*args,**kwargs):
            from tools.v21_combined_radio_probe import connection as factory
            kwargs.update(connection_factory=factory,capture_lifecycle=True,recovery_seconds=10)
            super().__init__(*args,**kwargs)
    receiver_process.ReceiverProcess=Observed
    from monitor.v21.radio.output import RadioDacSource
    original_init=RadioDacSource.__init__
    def paced(source,*args,**kwargs):
        original_init(source,*args,**kwargs)
        points=640 if os.environ.get('V21_COMBINED_PCM12')=='1' else 480
        if points==640:
            source.minimum_blocks=source.maximum_blocks=source.target_blocks=22
        source.chunk_interval=.9*points/source.rate
        source.chunk_burst=2
    RadioDacSource.__init__=paced
    try:
        from tools.gui_live_smoke_v21 import main as smoke
        return smoke()
    finally:
        receiver_process.ReceiverProcess=original
        RadioDacSource.__init__=original_init

if __name__=='__main__':raise SystemExit(main())

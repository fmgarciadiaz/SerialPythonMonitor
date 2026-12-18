"""Process-only high-rate profiles; installed V21 firmware/relay remain unchanged."""
import os
import re
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
PROFILES={(10,1379310):(116,5568),(12,1111111):(144,7488),
          (12,1126760):(142,7488),(12,1142857):(140,7488),
          (10,1428571):(112,5568),(10,1454545):(110,5568),(10,1481481):(108,5568),
          (12,1212121):(132,7488),(12,1176470):(136,7488),(14,1025641):(156,5952),
          (8,2461538):(65,3488),(8,2500000):(64,3488)}

def enable():
    bits=int(os.environ['V21_HIGH_BITS']);rate=int(os.environ['V21_HIGH_RATE'])
    channels=2 if os.environ.get('V21_DUAL_RATES') else 1
    if channels==2:
        from experiments.v21.node_prefetch.dual_stage import ADC16_PAIRS, ADC16_PERIODS, PROFILES as dual
        pairs, ladder=(ADC16_PAIRS,ADC16_PERIODS) if bits==16 else dual[bits]
        ticks=next(tick for tick in ladder if 160000000//tick==rate)
    else:
        ticks,pairs=PROFILES[(bits,rate)]
    pattern=rf'\{{\s*{bits}\s*,\s*{channels}\s*,\s*{ticks}\s*,\s*{pairs}\s*\}}'
    candidate=os.environ.get('V21_CANDIDATE_BUILD')
    paths=(Path(candidate)/'candidate_sources/native_profiles.h',Path(candidate)/'relay_native_profiles.h') if candidate else (ROOT/'arduino/v21/oscilloscope/sketch/native_profiles.h',ROOT/'arduino/v21/relay/native_profiles.h')
    for path in paths:
        if not re.search(pattern,path.read_text()):raise RuntimeError('Profile not in paired sources: '+str(path))
    from monitor.v21.receiver import unoq_native
    known=unoq_native.profile(bits,rate)
    slots=4 if channels==2 and bits==16 else int(os.environ.get('V21_CANDIDATE_QUEUE','4'))
    if known is None:
        unoq_native.PROFILES += (dict(bits=bits,channels=channels,ticks=ticks,node_pairs=pairs,queue_slots=slots,
                                      internal_only=True,headroom=False,validation='private diagnostic'),)
    elif channels==2:
        if (known['channels'],known['ticks'],known['node_pairs'])!=(channels,ticks,pairs):
            raise RuntimeError('Private dual rate conflicts with the monitor profile')
        unoq_native.PROFILES=tuple(dict(p,queue_slots=slots) if p is known else p for p in unoq_native.PROFILES)

def connection(serial):
    from contextlib import contextmanager
    @contextmanager
    def opened():
        enable()
        from monitor.v21.io.live_connection import installed_connection
        from monitor.v21.receiver.unoq_acquisition import Configuration
        from monitor.v21.receiver.unoq_config_receiver import OutputReceiver
        from tools.relay_wire_metrics_v19 import observe_connection,set_metrics_profile
        set_metrics_profile(int(os.environ['V21_HIGH_BITS']),int(os.environ['V21_HIGH_RATE']),configuration=Configuration)
        import json
        from monitor.v21.io.live_connection import installed_identity
        binding=os.environ.get('V21_PRIVATE_PAIR')
        def identity(device):
            actual=installed_identity(device,require_accepted=False)
            if actual!=json.loads(Path(binding).read_text()):raise RuntimeError('Private candidate identity differs')
            return actual
        with installed_connection(serial,**({'identity':identity} if binding else {})) as connected:
            with observe_connection(connected,Path(os.environ['V21_RADIO_WIRE_REPORT']),receiver_class=OutputReceiver,configuration=Configuration):yield connected
    return opened()

def main():
    bits=int(sys.argv[sys.argv.index('--bits')+1]);rate=int(sys.argv[sys.argv.index('--rate')+1])
    dual=os.environ.get('V21_DUAL_RATES')
    if not dual and (bits,rate) not in PROFILES:raise ValueError('Unsupported private profile')
    os.environ.update(V21_HIGH_BITS=str(bits),V21_HIGH_RATE=str(rate),
                      V21_RADIO_WIRE_REPORT=str(Path(sys.argv[sys.argv.index('--output')+1]).with_suffix('.wire.json')))
    enable()
    from monitor.v21 import app
    app.RATES=tuple(sorted(set(app.RATES)|{rate}))
    old_supported,old_catalog=app._configuration_supported,app.catalog_rates
    app._configuration_supported=lambda b,r:(b,r)==(bits,rate) or old_supported(b,r)
    app.catalog_rates=lambda b:(set(old_catalog(b) or ())|{rate}) if b==bits else old_catalog(b)
    if not dual and bits in (8,14):
        from monitor.v21.radio import output as radio_output, output_panel as radio_output_panel
        old=radio_output.acquisition_error
        def private_guard(config):
            ticks,pairs=PROFILES[(bits,rate)]
            return None if (config.bits,config.rate,config.period,config.node_pairs)==(bits,rate,ticks,pairs) else old(config)
        radio_output.acquisition_error=radio_output_panel.acquisition_error=private_guard
    from monitor.v21.io import receiver_process
    original=receiver_process.ReceiverProcess
    class Observed(original):
        def __init__(self,*args,**kwargs):
            from tools.v21_high_bits_probe import connection as factory
            kwargs.update(connection_factory=factory,capture_lifecycle=True,recovery_seconds=10)
            super().__init__(*args,**kwargs)
    receiver_process.ReceiverProcess=Observed
    from tools.gui_live_smoke_v21 import main as smoke
    return smoke()

if __name__=='__main__':raise SystemExit(main())

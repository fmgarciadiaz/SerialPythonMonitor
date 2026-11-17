"""Process-only ADC8/72 profile. Never edits the public rate catalog."""
from contextlib import contextmanager

RATE=160000000//72
PROFILE=dict(bits=8,channels=1,ticks=72,node_pairs=3488,queue_slots=16,
             internal_only=True,headroom=False,validation='private 2.222MS/s candidate')

@contextmanager
def profile_context():
    from monitor.v20.receiver import unoq_native as native
    original=native.PROFILES
    existing=[p for p in original if p['bits']==8 and p['ticks']==72]
    if existing:
        from monitor.v20.receiver.unoq_acquisition import experimental_adc8,Configuration
        if len(existing)!=1 or not (existing[0]==PROFILE or experimental_adc8(Configuration(8,RATE))):raise ValueError('Unexpected active profile')
        yield
        return
    native.PROFILES=original+(dict(PROFILE),)
    try:yield
    finally:native.PROFILES=original


def audio_context():
    from monitor.v20 import radio_output,radio_output_panel
    modules=(radio_output,radio_output_panel)
    old=[(m,m.acquisition_error) for m in modules]
    def guard(config):
        p=getattr(config,'_native',None) or {}
        if (config.bits,config.rate,p.get('ticks'),p.get('node_pairs'),p.get('channels'))==(8,RATE,72,3488,1):return None
        return old[0][1](config)
    for m,_ in old:m.acquisition_error=guard
    # Match the validated 2M host cadence only for the private 72-tick tuple.
    poll=radio_output_panel.radio_poll_interval
    def interval(source,config,input_rate,input_source):
        if getattr(config,'bits',None)==8 and getattr(config,'period',None)==72 and input_rate==40000 and input_source=='RADIO' and source.rate==40000:return .08
        return poll(source,config,input_rate,input_source)
    radio_output_panel.radio_poll_interval=interval
    def restore():
        for m,fn in old:m.acquisition_error=fn
        radio_output_panel.radio_poll_interval=poll
    return restore

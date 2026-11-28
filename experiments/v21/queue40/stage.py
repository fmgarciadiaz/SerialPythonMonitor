"""Private 40-slot acquisition candidate; keep the SRAM bounds assertion."""

def candidate(sketch,relay):
    sketch,relay=dict(sketch),dict(relay)
    source=sketch['acquisition_storage.h']
    old=b'constexpr unsigned max_slots = 32;'
    if source.count(old)!=1:raise ValueError('Unexpected acquisition storage')
    sketch['acquisition_storage.h']=source.replace(old,b'constexpr unsigned max_slots = 40;',1)
    for files in (sketch,relay):
        source=files['high_rate_profile.h']
        old=b'?32U:4U'
        if source.count(old)!=1:raise ValueError('Unexpected queue profile')
        files['high_rate_profile.h']=source.replace(old,b'?40U:4U',1)
    return sketch,relay

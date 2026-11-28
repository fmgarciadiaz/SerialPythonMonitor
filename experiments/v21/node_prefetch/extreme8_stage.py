"""Private 8-bit profiles at 65/64 ticks; retain installed high-rate recipe."""
def candidate(sketch,relay):
    sketch,relay=dict(sketch),dict(relay)
    for files in (sketch,relay):
        s=files['native_profiles.h'];anchor=b'    {8, 1, 66, 3488},'
        if s.count(anchor)!=1:raise ValueError('Native profile anchor changed')
        files['native_profiles.h']=s.replace(anchor,anchor+b'\n    {8, 1, 65, 3488},\n    {8, 1, 64, 3488},',1)
        s=files['high_rate_profile.h']
        old=b'(bits==8 && ticks==66 && pairs==3488)';new=old+b' || (bits==8 && ticks==65 && pairs==3488) || (bits==8 && ticks==64 && pairs==3488)'
        if s.count(old)!=1:raise ValueError('High-rate anchor changed')
        s=s.replace(old,new,1)
        old=b'ticks==66 || ticks==67';new=b'ticks==64 || ticks==65 || ticks==66 || ticks==67'
        if s.count(old)!=1:raise ValueError('SPI40 anchor changed')
        files['high_rate_profile.h']=s.replace(old,new,1)
    s=sketch['sketch.ino'];old=b'(acquisition::period==67U || acquisition::period==66U)';new=b'(acquisition::period==67U || acquisition::period==66U || acquisition::period==65U || acquisition::period==64U)'
    if s.count(old)!=1:raise ValueError('Firmware scratch anchor changed')
    sketch['sketch.ino']=s.replace(old,new,1)
    s=relay['unoq_config_stream.c']
    for old,new in ((b'checker.period==((3488U<<16)|67U) || checker.period==((3488U<<16)|66U)',
                     b'checker.period==((3488U<<16)|67U) || checker.period==((3488U<<16)|66U) || checker.period==((3488U<<16)|65U) || checker.period==((3488U<<16)|64U)'),
                    (b'profile->ticks==67 || profile->ticks==66',b'profile->ticks==67 || profile->ticks==66 || profile->ticks==65 || profile->ticks==64')):
        if s.count(old)!=1:raise ValueError('Relay anchor changed')
        s=s.replace(old,new,1)
    relay['unoq_config_stream.c']=s
    return sketch,relay

def diagnostic(sketch,relay):
    return acquisition_diagnostic(*candidate(sketch, relay))


def acquisition_diagnostic(sketch, relay):
    """Annotate fatal frames without adding transport profiles."""
    sketch = dict(sketch)
    def once(data,old,new):
        old,new=old.encode(),new.encode()
        if data.count(old)!=1:raise ValueError('Diagnostic anchor changed')
        return data.replace(old,new,1)
    s=sketch['acquisition.h']
    s=once(s,'static volatile uint32_t dropped_nodes = 0, fatal_errors = 0;',
             'static volatile uint32_t dropped_nodes = 0, fatal_errors = 0, fatal_reason = 0;')
    s=once(s,'static void fail() {','static void fail(uint32_t reason=0) {\n    fatal_reason=reason;')
    s=once(s,'        if (elapsed_us(last_poll) >= node_us() || hardware_error()) {\n            fail(); return;\n        }',
             '        if (elapsed_us(last_poll) >= node_us()) { fail(1); return; }\n        if (hardware_error()) { fail(2); return; }')
    s=once(s,'            valid = valid && both_dma_in_node(active ^ 1U) && !hardware_error() &&\n                    elapsed_us(copying) < node_us();',
             '            if (!valid) fatal_reason=3;\n            if (valid && !both_dma_in_node(active ^ 1U)) { valid=false; fatal_reason=4; }\n            if (valid && hardware_error()) { valid=false; fatal_reason=5; }\n            if (valid && !(elapsed_us(copying) < node_us())) { valid=false; fatal_reason=6; }')
    s=once(s,'                valid=valid && slack>0;',
             '                if (valid && !(slack>0)) { valid=false; fatal_reason=7; }')
    s=once(s,'                fail(); return;\n            }\n            if (reserved) {',
             '                fail(fatal_reason); return;\n            }\n            if (reserved) {')
    s=once(s,'    dropped_nodes = fatal_errors = 0;','    dropped_nodes = fatal_errors = fatal_reason = 0;')
    sketch['acquisition.h']=s
    s=sketch['sketch.ino']
    s=once(s,'    put32(frame+108,acquisition::send_previous);put32(frame+112,acquisition::produced);',
             '    put32(frame+108,acquisition::fatal_errors ? acquisition::fatal_reason : acquisition::send_previous);put32(frame+112,acquisition::produced);')
    sketch['sketch.ino']=s
    return sketch,relay

def priority_diagnostic(sketch,relay):
    sketch,relay=diagnostic(sketch,relay)
    s=sketch['acquisition.h']
    old=b'                    producer, nullptr, nullptr, nullptr, PRIORITY_SERIAL, 0, K_NO_WAIT);'
    new=b'                    producer, nullptr, nullptr, nullptr, (native() && bits==8 && period==64U) ? PRIORITY_SERIAL-1 : PRIORITY_SERIAL, 0, K_NO_WAIT);'
    if s.count(old)!=1:raise ValueError('Producer priority anchor changed')
    sketch['acquisition.h']=s.replace(old,new,1)
    return sketch,relay

def priority_candidate(sketch,relay):
    sketch,relay=candidate(sketch,relay)
    s=sketch['acquisition.h']
    old=b'                    producer, nullptr, nullptr, nullptr, PRIORITY_SERIAL, 0, K_NO_WAIT);'
    new=b'                    producer, nullptr, nullptr, nullptr, (native() && bits==8 && period==64U) ? PRIORITY_SERIAL-1 : PRIORITY_SERIAL, 0, K_NO_WAIT);'
    if s.count(old)!=1:raise ValueError('Producer priority anchor changed')
    sketch['acquisition.h']=s.replace(old,new,1)
    return sketch,relay

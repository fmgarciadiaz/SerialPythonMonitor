"""Private higher-rate build that exposes a fatal reason only in fatal frames.

The production sources are not changed. Frame offset 108 is otherwise the
previous send duration; this private build replaces it only after a fatal stop.
"""
import hashlib
from experiments.v20.higher_rates.profile import candidate as higher_candidate

_BASE={'acquisition.h':'e8c2c8e11e3eb51d036407348d30b3a4cdc3a197d739a5b0d484888cdd6f46d9',
       'sketch.ino':'3613642dc20b3ff5545584f752e234a7d6c9db3ba73c5251d7c1e41a8998ec15'}


def _once(data,old,new):
    if data.count(old)!=1:raise ValueError('Diagnostic source anchor changed or repeated')
    return data.replace(old,new,1)


def candidate(sketch,relay):
    for name,digest in _BASE.items():
        if name not in sketch or hashlib.sha256(sketch[name]).hexdigest()!=digest:
            raise ValueError('Diagnostic baseline drift: '+name)
    staged,paired=higher_candidate(sketch,relay)
    acquisition=staged['acquisition.h']
    acquisition=_once(acquisition,
        b'static volatile uint32_t dropped_nodes = 0, fatal_errors = 0;',
        b'static volatile uint32_t dropped_nodes = 0, fatal_errors = 0, fatal_reason = 0;')
    acquisition=_once(acquisition,b'static void fail() {',
        b'static void fail(uint32_t reason=0) {\n    fatal_reason=reason;')
    acquisition=_once(acquisition,
        b'        if (elapsed_us(last_poll) >= node_us() || hardware_error()) {\n            fail(); return;\n        }',
        b'        if (elapsed_us(last_poll) >= node_us()) { fail(1); return; }\n'
        b'        if (hardware_error()) { fail(2); return; }')
    acquisition=_once(acquisition,
        b'                fail(); return;\n            }\n            if (reserved) {',
        b'                fail(3); return;\n            }\n            if (reserved) {')
    acquisition=_once(acquisition,b'    dropped_nodes = fatal_errors = 0;',
        b'    dropped_nodes = fatal_errors = fatal_reason = 0;')
    sketch_source=staged['sketch.ino']
    sketch_source=_once(sketch_source,
        b'    put32(frame+108,acquisition::send_previous);put32(frame+112,acquisition::produced);',
        b'    put32(frame+108,acquisition::fatal_errors ? acquisition::fatal_reason : acquisition::send_previous);put32(frame+112,acquisition::produced);')
    staged['acquisition.h']=acquisition
    staged['sketch.ino']=sketch_source
    return staged,paired


def candidate_2500(sketch,relay):
    """Add a single 64-tick profile to an isolated diagnostic pair."""
    staged,paired=candidate(sketch,relay)
    for files in (staged,paired):
        add_2500_profiles(files)
    return staged,paired


def add_2500_profiles(files):
    files['native_profiles.h']=_once(files['native_profiles.h'],
        b'    {8, 1, 66, 3488},\n',
        b'    {8, 1, 64, 3488},\n    {8, 1, 66, 3488},\n')
    high=files['high_rate_profile.h']
    high=_once(high,b'(bits==8 && ticks==66 && pairs==3488) || ',
        b'(bits==8 && ticks==64 && pairs==3488) || (bits==8 && ticks==66 && pairs==3488) || ')
    high=_once(high,b'(ticks==66 || ticks==67 || ticks==72 || ticks==170',
        b'(ticks==64 || ticks==66 || ticks==67 || ticks==72 || ticks==170')
    files['high_rate_profile.h']=high


def candidate_2500_detail(sketch,relay):
    """Separate sample, DMA ownership, hardware, copy-time and slack failures."""
    staged,paired=candidate_2500(sketch,relay)
    data=staged['acquisition.h']
    data=_once(data,
        b'            valid = valid && both_dma_in_node(active ^ 1U) && !hardware_error() &&\n'
        b'                    elapsed_us(copying) < node_us();',
        b'            if (valid && !both_dma_in_node(active ^ 1U)) { valid=false; fatal_reason=4; }\n'
        b'            if (valid && hardware_error()) { valid=false; fatal_reason=5; }\n'
        b'            if (valid && !(elapsed_us(copying) < node_us())) { valid=false; fatal_reason=6; }')
    data=_once(data,b'                valid=valid && slack>0;',
        b'                if (valid && !(slack>0)) { valid=false; fatal_reason=7; }')
    data=_once(data,b'                fail(3); return;',
        b'                fail(fatal_reason ? fatal_reason : 3); return;')
    staged['acquisition.h']=data
    return staged,paired

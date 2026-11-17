from pathlib import Path
from experiments.v20.wav_chunk_profile.stage import once


def candidate(files):
    files=dict(files)
    text=once(files['sample_packing.h'].decode(),'#pragma once','#pragma once\n#include "pack8.h"')
    text=once(text,'''        for (unsigned i = 0; i < count; ++i) dest[i] = uint8_t(samples[i].ch1);
        return count;''','''        return scope_pack8::pack(dest,samples,count);''')
    files['sample_packing.h']=text.encode()
    if 'pack8.h' in files:raise ValueError('Already packed')
    files['pack8.h']=Path(__file__).with_name('pack8.h').read_bytes()
    return files

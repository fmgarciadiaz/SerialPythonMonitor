"""Private frame-copy patch; no changes to producer or ownership."""
from pathlib import Path
from experiments.v20.wav_chunk_profile.stage import once


def candidate(files):
    files=dict(files)
    text=once(files['sketch.ino'].decode(),'#include "batch_command.h"','#include "batch_command.h"\n#include "frame_copy.h"')
    text=once(text,'            memcpy(packet,sample_ready[slot]->bytes,BLOCK_BYTES);',
        '            static_assert(BLOCK_BYTES==scope_frame_copy::bytes);\n            scope_frame_copy::copy(packet,sample_ready[slot]->bytes);')
    files['sketch.ino']=text.encode()
    if 'frame_copy.h' in files:raise ValueError('Frame copy already applied')
    files['frame_copy.h']=Path(__file__).with_name('frame_copy.h').read_bytes()
    return files

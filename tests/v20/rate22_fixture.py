"""Historical pre-rate22 input, reconstructed in memory after incorporation."""
from experiments.v20.wav_chunk_profile.stage import once


def baseline(files):
    files=dict(files)
    for name in ('native_profiles.h','high_rate_profile.h'):
        if name not in files:continue
        text=files[name].decode()
        if name=='native_profiles.h' and '    {8, 1, 72, 3488},\n' in text:
            text=once(text,'    {8, 1, 72, 3488},\n','')
        elif name=='high_rate_profile.h' and '(bits==8 && ticks==72 && pairs==3488) || ' in text:
            text=once(text,'(bits==8 && ticks==72 && pairs==3488) || ','')
            text=once(text,'ticks==72 || ','')
        files[name]=text.encode()
    if 'sketch.ino' in files and '#include "frame_copy.h"' in files['sketch.ino'].decode():
        text=once(files['sketch.ino'].decode(),'#include "frame_copy.h"\n','')
        text=once(text,'            static_assert(BLOCK_BYTES==scope_frame_copy::bytes);\n            scope_frame_copy::copy(packet,sample_ready[slot]->bytes);','            memcpy(packet,sample_ready[slot]->bytes,BLOCK_BYTES);')
        files['sketch.ino']=text.encode()
    if 'sample_packing.h' in files and '#include "pack8.h"' in files['sample_packing.h'].decode():
        text=once(files['sample_packing.h'].decode(),'#include "pack8.h"\n','')
        text=once(text,'        return scope_pack8::pack(dest,samples,count);','        for (unsigned i = 0; i < count; ++i) dest[i] = uint8_t(samples[i].ch1);\n        return count;')
        files['sample_packing.h']=text.encode()
    files.pop('frame_copy.h',None);files.pop('pack8.h',None)
    return files

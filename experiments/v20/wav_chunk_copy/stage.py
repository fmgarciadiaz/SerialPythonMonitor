"""Private two-pass PCM candidate; no writes to production source files."""
from pathlib import Path


def candidate(files):
    from experiments.v20.wav_chunk_profile.stage import once
    files=dict(files)
    text=files['wav_dma.h'].decode()
    text=once(text,'#include "wav_storage.h"','#include "wav_storage.h"\n#include "pcm_copy.h"')
    text=once(text,'    for(unsigned i=0;i<count;++i) data[slot*scope_wav::POINTS+i]=scope_wav::get16(p+2*i);',
              '    scope_wav_copy::copy_codes(data+slot*scope_wav::POINTS,p,count);')
    files['wav_dma.h']=text.encode()
    text=once(files['wav.h'].decode(),
        '            for(unsigned i=0;i<r.count;++i) if(scope_wav::get16(r.samples+2*i)>4095) reason=scope_control::UNSUPPORTED;',
        '            if(!scope_wav_copy::valid_codes(r.samples,r.count)) reason=scope_control::UNSUPPORTED;')
    files['wav.h']=text.encode()
    files['pcm_copy.h']=Path(__file__).with_name('pcm_copy.h').read_bytes()
    return files

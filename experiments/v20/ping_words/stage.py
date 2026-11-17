"""Isolated PING payload load optimization; CRC and all guards unchanged."""
from pathlib import Path
from experiments.v20.wav_chunk_profile.stage import once

OLD='''    for(size_t i=0;i<PAYLOAD_BYTES/4;++i) {
        uint32_t actual;
        __builtin_memcpy(&actual,p+HEADER_BYTES+i*4,4);
        // SCP1 and the STM32 are little endian; host contract checks this too.
#if __BYTE_ORDER__ != __ORDER_LITTLE_ENDIAN__
        actual=__builtin_bswap32(actual);
#endif
        if(actual!=(seed^masks[i]))return false;
    }
    return true;'''
NEW='''    return scope_ping_words::matches(p+HEADER_BYTES,masks,seed,PAYLOAD_BYTES/4);'''

def candidate(files):
    files=dict(files)
    text=files['benchmark_protocol.h'].decode()
    text=once(text,'#pragma once','#pragma once\n#include "ping_words.h"')
    files['benchmark_protocol.h']=once(text,OLD,NEW).encode()
    if 'ping_words.h' in files:raise ValueError('Already applied')
    files['ping_words.h']=Path(__file__).with_name('ping_words.h').read_bytes()
    return files


def original_protocol(data):
    """Reconstruct the historical test input after this patch is incorporated.

    Returns bytes only; never rewrites the live firmware source tree.
    """
    text=data.decode()
    if '#include "ping_words.h"' in text:
        text=once(text,'#include "ping_words.h"\n','')
        text=once(text,NEW,OLD)
    return text.encode()

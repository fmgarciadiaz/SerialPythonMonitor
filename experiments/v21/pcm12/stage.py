"""Exclusive private PCM12 pair. Marker byte 26 must equal one."""
from pathlib import Path


def once(source, old, new):
    if source.count(old) != 1:
        raise ValueError('PCM12 baseline changed near ' + repr(old[:60]))
    return source.replace(old, new, 1)


def candidate(sketch, relay):
    sketch, relay = dict(sketch), dict(relay)
    protocol = sketch['wav_protocol.h']
    protocol = once(protocol,b'POINTS=480, SLOTS=30',b'POINTS=640, SLOTS=22')
    protocol = once(protocol,b'p[26] || p[27]',b'p[26]!=1 || p[27]')
    protocol = once(protocol,b'28+count*2',b'28+(count*12+7)/8')
    protocol = once(protocol,b'    if(!chunk &&',b'    if(chunk && (count&1U) && (p[28+(count*12+7)/8-1]&0xf0U)) return false;\n    if(!chunk &&')
    sketch['wav_protocol.h'] = protocol
    wav = sketch['wav.h']
    wav = once(wav,b'if(!scope_wav_copy::valid_codes(r.samples,r.count)) reason=scope_control::UNSUPPORTED;',b'// PCM12 decoding limits every sample to 0..4095; padding was checked by decode.')
    sketch['wav.h'] = wav
    dma = sketch['wav_dma.h']
    dma = once(dma,b'#include "pcm_copy.h"',b'#include "pcm_copy.h"\n#include "pcm12.h"')
    dma = once(dma,b'    scope_wav_copy::copy_codes(data+slot*scope_wav::POINTS,p,count);',b'    scope_pcm12::unpack(data+slot*scope_wav::POINTS,p,count,scope_pcm12::bytes(count));')
    sketch['wav_dma.h'] = dma
    sketch['pcm12.h'] = Path(__file__).with_name('pcm12.h').read_bytes()
    text = relay['config_relay_protocol.h']
    text = once(text,b'get32(p+48)!=30',b'get32(p+48)!=30 && get32(p+48)!=22')
    text = once(text,b'count>480 || p[26] || p[27]',b'count>640 || p[26]!=1 || p[27]')
    text = once(text,b'end+=count*2;\n            for(unsigned i=28;i<end;i+=2) if(get16(p+i)>4095) return false;',b'end+=(count*12+7)/8;\n            if((count&1U) && (p[end-1]&0xf0U)) return false;')
    relay['config_relay_protocol.h'] = text
    return sketch, relay

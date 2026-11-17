"""Reconstruct the historical pre-copy source fixture without touching files."""
from pathlib import Path


def original_sources():
    root=Path(__file__).resolve().parents[2]/'arduino/v20/oscilloscope/sketch'
    files={p.name:p.read_bytes() for p in root.iterdir() if p.is_file()}
    if 'pcm_copy.h' in files:
        files.pop('pcm_copy.h')
        dma=files['wav_dma.h'].decode()
        assert dma.count('#include "pcm_copy.h"\n')==1
        assert dma.count('    scope_wav_copy::copy_codes(data+slot*scope_wav::POINTS,p,count);')==1
        files['wav_dma.h']=dma.replace('#include "pcm_copy.h"\n','').replace(
            '    scope_wav_copy::copy_codes(data+slot*scope_wav::POINTS,p,count);',
            '    for(unsigned i=0;i<count;++i) data[slot*scope_wav::POINTS+i]=scope_wav::get16(p+2*i);').encode()
        wav=files['wav.h'].decode()
        assert wav.count('            if(!scope_wav_copy::valid_codes(r.samples,r.count)) reason=scope_control::UNSUPPORTED;')==1
        files['wav.h']=wav.replace(
            '            if(!scope_wav_copy::valid_codes(r.samples,r.count)) reason=scope_control::UNSUPPORTED;',
            '            for(unsigned i=0;i<r.count;++i) if(scope_wav::get16(r.samples+2*i)>4095) reason=scope_control::UNSUPPORTED;').encode()
    return files

"""Reply-only candidate. Decoder and protocol bytes must remain unchanged."""
from pathlib import Path

def candidate(files):
    source=files['wav_protocol.h']
    anchor=b'SCOPE_WAV_FAST inline void encode('
    replacement=Path(__file__).with_name('wav_protocol.h').read_bytes()
    if source.count(anchor)!=1 or replacement.split(b'// memcpy keeps')[0]!=source.split(anchor)[0]:
        raise ValueError('Reply encoder baseline changed')
    result=dict(files);result['wav_protocol.h']=replacement
    return result

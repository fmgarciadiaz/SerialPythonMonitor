"""Private PCM12 host binding. Never installed into the product protocol."""
from contextlib import contextmanager
import struct,zlib
from monitor.v21.receiver import unoq_wav as wav
from monitor.v21.receiver.unoq_usb import ProtocolError
from experiments.v21.pcm12.protocol import chunk

def status(p):
    if len(p)!=992 or struct.unpack_from('<4sHH',p)!=(b'SCP1',4,12) or struct.unpack_from('<I',p,12)[0]!=972 or zlib.crc32(memoryview(p)[:988])!=struct.unpack_from('<I',p,988)[0]:
        raise ProtocolError('Estado PCM12 inválido')
    rid,session,state,reason,free,accepted,played,total,rate=struct.unpack_from('<IIBBHIIII',p,16)
    mask,slots=struct.unpack_from('<II',p,44)
    try:
        state=wav.State(state)
        if not 0x80000000<=rid<0xffffffff or slots!=22 or mask!=7 or not 0<=free<=slots or played>accepted or accepted>total or reason not in range(5) or rate not in wav.RATES or any(p[52:988]):raise ValueError()
    except ValueError as exc:raise ProtocolError('Estado PCM12 contradictorio') from exc
    return wav.Status(rid,session,state,reason,free,accepted,played,total,rate,mask,slots)

@contextmanager
def binding():
    from monitor.v21.receiver import unoq_config_decoder as decoder
    original=(wav.CHUNK,wav.chunk,wav.status,decoder.wav_status)
    wav.CHUNK=640;wav.chunk=chunk;wav.status=status;decoder.wav_status=status
    try:yield
    finally:wav.CHUNK,wav.chunk,wav.status,decoder.wav_status=original

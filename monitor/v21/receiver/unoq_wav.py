"""SCP1 v3 WAV streaming contract; acknowledged chunks; Synth may reserve two credits."""
from dataclasses import dataclass
from enum import IntEnum
import struct
import zlib
import numpy as np
from monitor.v21.receiver.unoq_usb import ProtocolError

RATE = 20000
RATES = (20000,40000,50000)
CHUNK = 480
PCM12_CHUNK = 640
class State(IntEnum):
    IDLE=0
    BUFFERING=1
    PLAYING=2
    DONE=3
    UNDERRUN=4
    FAULT=5

def _frame(kind, rid):
    if not 0x80000000 <= rid < 0xffffffff: raise ValueError('Identificador WAV inválido')
    p=bytearray(992)
    struct.pack_into('<4sHHII',p,0,b'SCP1',4,kind,rid,972)
    return p

def _finish(p):
    struct.pack_into('<I',p,988,zlib.crc32(memoryview(p)[:988]))
    return bytes(p)

def command(rid, session=0, op=0, total=0, rate=20000):
    if op not in range(4) or not 0 <= session <= 0xffffffff or not 0 <= total <= 0xffffffff:
        raise ValueError('Comando WAV inválido')
    if rate not in RATES: raise ValueError("Tasa WAV no soportada")
    p=_frame(11,rid)
    struct.pack_into('<IB3xI',p,16,session,op,total)
    if op==1 and rate!=20000: struct.pack_into('<I',p,28,rate)
    return _finish(p)

def chunk(rid,session,offset,codes,*,pcm12=False):
    if pcm12:
        from monitor.v21.receiver.pcm12 import pack
        payload=pack(codes)
        p=_frame(13,rid)
        struct.pack_into('<IIHBB',p,16,session,offset,len(codes),1,0)
        p[28:28+len(payload)]=payload
        return _finish(p)
    data=np.asarray(codes)
    if data.ndim!=1 or not 1 <= len(data) <= CHUNK or data.dtype.kind not in 'ui' or np.any(data>4095) or np.any(data<0):
        raise ValueError('Muestras WAV inválidas')
    p=_frame(13,rid)
    struct.pack_into('<IIHH',p,16,session,offset,len(data),0)
    p[28:28+len(data)*2]=data.astype('<u2',copy=False).tobytes()
    return _finish(p)

@dataclass(frozen=True)
class Status:
    request_id:int
    session:int
    state:State
    reason:int
    free_blocks:int
    accepted:int
    played:int
    total:int
    rate:int
    rates_mask:int=1
    queue_slots:int=16

    @property
    def pcm12_supported(self):
        # Paired V21 advertises the 22x640 DAC geometry; legacy peers have 16/30.
        return self.queue_slots==22 and self.rates_mask==7

def status(p):
    if len(p)!=992 or struct.unpack_from('<4sHH',p)!=(b'SCP1',4,12) or struct.unpack_from('<I',p,12)[0]!=972 or zlib.crc32(memoryview(p)[:988])!=struct.unpack_from('<I',p,988)[0]:
        raise ProtocolError('Estado WAV inválido')
    rid,session,state,reason,free,accepted,played,total,rate=struct.unpack_from('<IIBBHIIII',p,16)
    mask,slots_field=struct.unpack_from("<II",p,44)
    slots=slots_field or 16
    try:
        state=State(state)
        if not 0x80000000<=rid<0xffffffff or slots_field not in (0,16,22,30) or (slots_field and mask!=7) or not 0<=free<=slots or played>accepted or accepted>total or reason not in range(5) or rate not in RATES or mask not in (0,7) or (mask==0 and rate!=20000) or any(p[52:988]): raise ValueError()
    except ValueError as exc: raise ProtocolError('Estado WAV contradictorio') from exc
    return Status(rid,session,state,reason,free,accepted,played,total,rate,mask or 1,slots)

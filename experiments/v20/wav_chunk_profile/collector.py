"""Decode complete private snapshots; this is not a wire integrity validator."""
from collections import deque
import struct
import zlib

NAMES=('decode_chunk','decode_query','poll_chunk','poll_query','validate','publish',
       'submit_chunk','submit_query','copy','flush','descriptor','clock_pair','clock_hz')


class Collector:
    def __init__(self,names=NAMES):
        self.names=tuple(names)
        self.pending={}
        self.completed=deque(maxlen=16)

    def feed(self,epoch,tag,value):
        if tag>>24!=0xd7:
            raise ValueError('Not private profiling metadata')
        generation=(tag>>16)&255;slot=(tag>>8)&255;word=tag&255
        if slot>=len(self.names) or word>3 or not 0<=value<=0xffffffff:
            raise ValueError('Invalid profiling field')
        key=(epoch,generation)
        if any(row['key']==key for row in self.completed):return
        if key not in self.pending:
            if len(self.pending)>=2:self.pending.pop(next(iter(self.pending)))
            self.pending[key]={}
        fields=self.pending[key];index=slot*4+word
        if index in fields and fields[index]!=value:
            raise ValueError('Snapshot changed within generation')
        fields[index]=value
        if len(fields)!=4*len(self.names):return
        stats={name:dict(count=fields[i*4],ticks=fields[i*4+1]|(fields[i*4+2]<<32),
                         maximum=fields[i*4+3]) for i,name in enumerate(self.names)}
        hz=stats['clock_hz']['ticks']
        if hz<=0:raise ValueError('Missing cycle frequency')
        for name,stat in stats.items():
            if name=='clock_hz':continue
            stat['mean_us']=stat['ticks']/stat['count']/hz*1e6 if stat['count'] else None
            stat['max_us']=stat['maximum']/hz*1e6
        self.completed.append(dict(key=key,clock_hz=hz,stats=stats))
        del self.pending[key]

    def report(self):
        return dict(performance_acceptance_eligible=False,snapshots=list(self.completed),
                    incomplete_snapshots=len(self.pending),
                    note='Raw cumulative instrumented cycles. Nested stages overlap; do not sum. No timer-overhead subtraction or margin qualification.')


class Stream:
    """Observe original bytes. Keep CRC/sequence/drop checks; never rewrite frames."""
    def __init__(self,names=NAMES):
        self.buffer=bytearray();self.sequence=None;self.frames=0;self.samples=0
        self.collector=Collector(names)

    def feed(self,data):
        self.buffer.extend(data);offset=0
        while len(self.buffer)-offset>=992:
            p=bytes(self.buffer[offset:offset+992]);offset+=992
            magic,version,kind,seq,length=struct.unpack_from('<4sHHII',p)
            if (magic,version,length)!=(b'SCP1',4,972) or zlib.crc32(p[:988])!=struct.unpack_from('<I',p,988)[0]:
                raise ValueError('Profiling stream CRC/header error')
            if self.sequence is not None and (seq-self.sequence)&0xffffffff!=1:
                raise ValueError('Profiling stream sequence error')
            self.sequence=seq
            if kind!=20:continue
            rate,index,dropped,fatal,count,bits,channels,period,node,flags=struct.unpack_from('<IIIIHBBIII',p,48)
            if (rate,bits,channels,period)!=(2000000,8,1,80) or dropped or fatal or flags&1 or count>872:
                raise ValueError('Profiling stream acquisition error')
            self.frames+=1;self.samples+=count
            tag,value=struct.unpack_from('<II',p,108)
            self.collector.feed(flags>>1,tag,value)
        del self.buffer[:offset]

    def report(self):
        return dict(self.collector.report(),frames=self.frames,samples=self.samples,
                    pending_bytes=len(self.buffer))

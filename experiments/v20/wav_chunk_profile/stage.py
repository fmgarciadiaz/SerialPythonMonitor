"""Exact private instrumentation patches; never writes production files."""
from pathlib import Path


def once(text, old, new):
    if text.count(old)!=1:
        raise ValueError('Instrumentation anchor changed: '+old[:65])
    return text.replace(old,new)


def instrument(files):
    files=dict(files)
    text=files['sketch.ino'].decode()
    text=once(text,'#include "batch_command.h"','#include "profile.h"\n#include "batch_command.h"')
    text=once(text,'        seal(packet);', '''        if(get16(packet+6)==20) {
            uint32_t tag,value;wav_profile::emit(k_cycle_get_32(),tag,value);
            put32(packet+108,tag);put32(packet+112,value);
        }
        seal(packet);''')
    # Startup-only calibration, before starting acquisition/output threads.
    text=once(text,'void setup() {','void setup() {\n    wav_profile::calibrate();')
    files['sketch.ino']=text.encode()
    text=files['batch_command.h'].decode()
    text=once(text,'    else if((kind==11 || kind==13) && scope_wav::decode(p,992,out.wav))out.kind=Kind::Wav;', '''    else if(kind==11 || kind==13) {
        const auto t=wav_profile::begin();
        const bool valid=scope_wav::decode(p,992,out.wav);
        if(kind==13 || (valid && out.wav.op==scope_wav::QUERY))
            wav_profile::finish(kind==13?wav_profile::DecodeChunk:wav_profile::DecodeQuery,t);
        if(valid)out.kind=Kind::Wav;
    }''')
    files['batch_command.h']=text.encode()
    text=files['wav.h'].decode()
    text=once(text,'    const unsigned key=irq_lock();\n    poll();', '''    const unsigned key=irq_lock();
    const bool measured=r.chunk || r.op==scope_wav::QUERY;
    const auto submitted=measured?wav_profile::begin():0;
    const auto polled=measured?wav_profile::begin():0;
    poll();
    if(measured)wav_profile::finish(r.chunk?wav_profile::PollChunk:wav_profile::PollQuery,polled);''')
    text=once(text,'        irq_unlock(key);return result;', '''        if(measured)wav_profile::finish(r.chunk?wav_profile::SubmitChunk:wav_profile::SubmitQuery,submitted);
        irq_unlock(key);return result;''')
    text=once(text,'            for(unsigned i=0;i<r.count;++i) if(scope_wav::get16(r.samples+2*i)>4095) reason=scope_control::UNSUPPORTED;', '''            const auto validated=wav_profile::begin();
            for(unsigned i=0;i<r.count;++i) if(scope_wav::get16(r.samples+2*i)>4095) reason=scope_control::UNSUPPORTED;
            wav_profile::finish(wav_profile::Validate,validated);''')
    text=once(text,'                wav_hw::publish(queue.tail,r.samples,r.count,queue.accepted+r.count==queue.total);', '''                const auto published=wav_profile::begin();
                wav_hw::publish(queue.tail,r.samples,r.count,queue.accepted+r.count==queue.total);
                wav_profile::finish(wav_profile::Publish,published);''')
    text=once(text,'\n    irq_unlock(key);return result;\n', '''
    if(measured)wav_profile::finish(r.chunk?wav_profile::SubmitChunk:wav_profile::SubmitQuery,submitted);
    irq_unlock(key);return result;
''')
    files['wav.h']=text.encode()
    text=files['wav_dma.h'].decode()
    text=once(text,'    for(unsigned i=0;i<count;++i) data[slot*scope_wav::POINTS+i]=scope_wav::get16(p+2*i);', '''    const auto copied=wav_profile::begin();
    for(unsigned i=0;i<count;++i) data[slot*scope_wav::POINTS+i]=scope_wav::get16(p+2*i);
    wav_profile::finish(wav_profile::Copy,copied);
    const auto flushed=wav_profile::begin();''')
    text=once(text,'    descriptor(slot,false,count,final);', '''    wav_profile::finish(wav_profile::Flush,flushed);
    const auto described=wav_profile::begin();
    descriptor(slot,false,count,final);
    wav_profile::finish(wav_profile::Descriptor,described);''')
    files['wav_dma.h']=text.encode()
    files['profile.h']=Path(__file__).with_name('profile.h').read_bytes()
    return files

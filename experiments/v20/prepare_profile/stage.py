"""Sampled private SPI copy/release profiling; production tree unchanged."""
from pathlib import Path
from experiments.v20.wav_chunk_profile.stage import once

NAMES=('prepare_total','word_copy','slot_release','unused3','unused4','unused5',
       'unused6','unused7','unused8','unused9','unused10','clock_pair','clock_hz')
SLOTS=('PrepareTotal','WordCopy','SlotRelease','Unused3','Unused4','Unused5',
       'Unused6','Unused7','Unused8','Unused9','Unused10')


def instrument(files):
    files=dict(files)
    header=Path(__file__).resolve().parents[1]/'wav_chunk_profile/profile.h'
    text=header.read_text()
    old='DecodeChunk, DecodeQuery, PollChunk, PollQuery,\n    Validate, Publish, SubmitChunk, SubmitQuery, Copy, Flush, Descriptor'
    text=once(text,old,', '.join(SLOTS))
    text=once(text,'static uint32_t clock_hz=0;', 'static uint32_t clock_hz=0;\nstatic bool sampled=true;static unsigned batches=0;')
    text=once(text,'inline uint32_t begin() { return k_cycle_get_32(); }', 'inline uint32_t begin() { return sampled?k_cycle_get_32():0; }')
    text=once(text,'    record(slot,uint32_t(k_cycle_get_32()-started));','    if(sampled)record(slot,uint32_t(k_cycle_get_32()-started));')
    files['profile.h']=text.encode()
    text=files['sketch.ino'].decode()
    text=once(text,'#include "batch_command.h"','#include "profile.h"\n#include "batch_command.h"')
    text=once(text,'void setup() {','void setup() {\n    wav_profile::calibrate();wav_profile::sampled=false;')
    text=once(text,'            memcpy(packet,sample_ready[slot]->bytes,BLOCK_BYTES);', '''            const auto copied=wav_profile::begin();
            memcpy(packet,sample_ready[slot]->bytes,BLOCK_BYTES);
            wav_profile::finish(wav_profile::WordCopy,copied);''')
    text=once(text,'            if(scope_batch2::early_slot_release(half)) k_sem_give(&spi40_free);', '''            if(scope_batch2::early_slot_release(half)) {
                const auto released=wav_profile::begin();k_sem_give(&spi40_free);
                wav_profile::finish(wav_profile::SlotRelease,released);
            }''')
    text=once(text,'        seal(packet);', '''        if(get16(packet+6)==20) {
            uint32_t tag,value;wav_profile::emit(k_cycle_get_32(),tag,value);
            put32(packet+108,tag);put32(packet+112,value);
        }
        seal(packet);''')
    text=once(text,'    const uint32_t prepared_at=k_cycle_get_32();', '''    wav_profile::sampled=acquisition::bits==8 && acquisition::period==80 && (++wav_profile::batches%16U)==0;
    const uint32_t prepared_at=k_cycle_get_32();''')
    text=once(text,'    prepare_us=elapsed_us(prepared_at);', '''    wav_profile::finish(wav_profile::PrepareTotal,prepared_at);
    prepare_us=elapsed_us(prepared_at);''')
    files['sketch.ino']=text.encode()
    return files

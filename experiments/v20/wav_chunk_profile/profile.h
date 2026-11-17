#pragma once
#include <cstdint>

// Private diagnostic only. Called exclusively by the SPI command thread:
// never instrument the timer's poll(), nor acquire another IRQ lock.
namespace wav_profile {
enum Slot : unsigned { DecodeChunk, DecodeQuery, PollChunk, PollQuery,
    Validate, Publish, SubmitChunk, SubmitQuery, Copy, Flush, Descriptor,
    ClockPair, ClockHz, Slots };
struct Stat { uint32_t count=0; uint64_t ticks=0; uint32_t maximum=0; };
static Stat stats[Slots], frozen[Slots];
static uint32_t frozen_at=0;
static unsigned cursor=0;
static uint8_t generation=0;
static bool have_snapshot=false;
static uint32_t clock_hz=0;

inline uint32_t begin() { return k_cycle_get_32(); }
inline void record(unsigned slot,uint32_t elapsed) {
    auto &s=stats[slot];++s.count;s.ticks+=elapsed;
    if(elapsed>s.maximum)s.maximum=elapsed;
}
inline void finish(unsigned slot,uint32_t started) {
    record(slot,uint32_t(k_cycle_get_32()-started));
}
inline void calibrate() {
    clock_hz=uint32_t(sys_clock_hw_cycles_per_sec());
    stats[ClockHz].count=1;stats[ClockHz].ticks=clock_hz;stats[ClockHz].maximum=clock_hz;
    for(unsigned i=0;i<1000;++i) { const auto t=begin();finish(ClockPair,t); }
}
// Four words per stat, frozen once per second. Tag includes generation,
// stat and word index; the reader accepts only complete snapshots.
inline void emit(uint32_t now,uint32_t &tag,uint32_t &value) {
    if(!have_snapshot || uint32_t(now-frozen_at)>=clock_hz) {
        for(unsigned i=0;i<Slots;++i)frozen[i]=stats[i];
        frozen_at=now;cursor=0;++generation;have_snapshot=true;
    }
    const unsigned slot=cursor/4,word=cursor%4;
    const auto &s=frozen[slot];
    tag=0xd7000000U|(uint32_t(generation)<<16)|(slot<<8)|word;
    value=word==0?s.count:word==1?uint32_t(s.ticks):word==2?uint32_t(s.ticks>>32):s.maximum;
    cursor=(cursor+1)%(Slots*4);
}
}

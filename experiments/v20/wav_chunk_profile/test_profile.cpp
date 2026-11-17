#include <cassert>
#include <cstdint>
#include <iostream>
static uint32_t clock_value=0;
uint32_t k_cycle_get_32() {return clock_value++;}
uint32_t sys_clock_hw_cycles_per_sec() {return 160000000;}
#include "profile.h"
int main() {
    using namespace wav_profile;
    calibrate();assert(stats[ClockPair].count==1000);
    assert(stats[ClockPair].ticks==1000);
    clock_value=0xfffffffe;auto start=begin();clock_value=2;
    finish(DecodeChunk,start);assert(stats[DecodeChunk].ticks==4);
    stats[Publish].ticks=(uint64_t(5)<<32)|7;stats[Publish].count=10;
    uint32_t tag,value;
    emit(100,tag,value);const auto first_generation=generation;
    record(DecodeChunk,90); // The snapshot must not change mid-cycle.
    unsigned seen=0;
    for(unsigned n=0;n<Slots*4;++n) {
        emit(101,tag,value);
        assert(tag>>24==0xd7 && ((tag>>16)&255)==first_generation);
        unsigned slot=(tag>>8)&255,word=tag&255;
        if(slot==DecodeChunk && word==0)assert(value==1);
        if(slot==Publish && word==2)assert(value==5);
        ++seen;
    }
    assert(seen==Slots*4);
    emit(160000100,tag,value);assert(generation!=first_generation);
    assert(frozen[DecodeChunk].count==2);
    std::cout<<"PASS clock wrap, calibration, frozen snapshot and 64-bit words\n";
}

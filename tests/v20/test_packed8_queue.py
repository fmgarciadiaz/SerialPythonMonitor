"""Host equivalence and memory-safety test for the private packed queue experiment."""
import pathlib
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
SOURCE = r'''
#include "experiments/v20/packed8_queue/packed8_queue.h"
#include "arduino/v20/oscilloscope/sketch/node_validation_fast.h"
#include <cassert>
#include <chrono>
#include <cstdio>
#include <random>
#include <vector>
struct Pair { uint16_t a; };
using namespace scope_packed8_queue;
static void check(const std::vector<uint16_t>& a, const std::vector<uint32_t>& t,
                  uint32_t period, bool hp, uint32_t prev, unsigned offset) {
    size_t n = a.size();
    std::vector<Pair> ref(n);
    std::vector<uint16_t> adc(n + 2);
    std::vector<uint32_t> timestamps(n + 2);
    const size_t input_offset = offset % 2;
    for (size_t i=0;i<n;i++) { adc[i+input_offset]=a[i]; timestamps[i+input_offset]=t[i]; }
    const uint16_t* ap=adc.data()+input_offset;
    const uint32_t* tp=timestamps.data()+input_offset;
    std::vector<uint8_t> storage(n + 16, 0xa5);
    uint8_t *out = storage.data() + 4 + offset;
    bool expected = scope_validation_fast::validate_node<true,true>(ap,tp,n,8,period,hp,prev,ref.data());
    bool actual = validate<true>(ap,tp,n,period,hp,prev,out);
    assert(actual == expected);
    assert((validate<false>(ap,tp,n,period,hp,prev,nullptr) == expected));
    for (size_t i=0;i<4+offset;i++) assert(storage[i]==0xa5);
    for (size_t i=4+offset+n;i<storage.size();i++) assert(storage[i]==0xa5);
    if (actual) for (size_t i=0;i<n;i++) assert(out[i]==ref[i].a);
}
int main() {
    assert(active(8,1,66,3488) && active(8,1,67,3488));
    assert(!active(7,1,66,3488) && !active(8,2,66,3488));
    assert(!active(8,1,65,3488) && !active(8,1,68,3488) && !active(8,1,66,3487));
    std::vector<uint16_t> a(4,0); std::vector<uint32_t> t={0xfffffffeU,0xffffffffU,0,1};
    for (unsigned v=0;v<65536;v++) { a[v%4]=uint16_t(v); check(a,t,1,true,0xfffffffdU,v%4); a[v%4]=0; }
    std::mt19937 rng(4711);
    for (unsigned round=0;round<2000;round++) {
        size_t n = round%40; a.resize(n); t.resize(n);
        uint32_t period = 1+rng()%100, first = (round%2) ? rng() : 0xfffffff0U;
        for (size_t i=0;i<n;i++) {a[i]=rng()%256; t[i]=first+uint32_t(i)*period;}
        bool hp=round%2; uint32_t prev=first-period;
        if (n && round%5==0) a[rng()%n] |= 256;
        if (n && round%7==0) t[rng()%n]++;
        if (round%11==0) prev++;
        if (round%13==0) period=0;
        check(a,t,period,hp,prev,round%4);
    }
    // Brief, indicative host-only comparison; both paths include validation and copying.
    a.assign(3488,17); t.resize(a.size()); std::vector<Pair> ref(a.size());
    std::vector<uint8_t> out(a.size()); for(size_t i=0;i<t.size();i++) t[i]=uint32_t(i)*66;
    volatile unsigned sink=0;
    auto start=std::chrono::steady_clock::now();
    for(int k=0;k<1000;k++) sink += scope_validation_fast::validate_node<true,true>(a.data(),t.data(),a.size(),8,66,false,0,ref.data());
    auto mid=std::chrono::steady_clock::now();
    for(int k=0;k<1000;k++) sink += validate<true>(a.data(),t.data(),a.size(),66,false,0,out.data());
    auto end=std::chrono::steady_clock::now();
    std::printf("reference_us=%lld packed_us=%lld sink=%u\n", (long long)std::chrono::duration_cast<std::chrono::microseconds>(mid-start).count(), (long long)std::chrono::duration_cast<std::chrono::microseconds>(end-mid).count(), unsigned(sink));
}
'''

class Packed8QueueTest(unittest.TestCase):
    def test_equivalence_and_sanitizers(self):
        with tempfile.TemporaryDirectory() as d:
            src = pathlib.Path(d) / 'test.cpp'
            src.write_text(SOURCE)
            for flags in (['-O2'], ['-O1', '-g', '-fsanitize=address,undefined', '-fno-omit-frame-pointer']):
                exe = pathlib.Path(d) / 'test'
                subprocess.run(['c++', '-std=c++17', '-I', str(ROOT), *flags, str(src), '-o', str(exe)], check=True)
                subprocess.run([str(exe)], check=True, timeout=30)

if __name__ == '__main__':
    unittest.main()

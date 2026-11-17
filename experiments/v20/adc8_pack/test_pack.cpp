#include "pack8.h"
#include <cassert>
#include <iostream>
#include <random>
#include <vector>
struct Single {uint16_t ch1;};
struct Pair {uint16_t ch1,ch2;};
template<class T> unsigned check() {
    std::mt19937 r(0x72);unsigned cases=0;
    for(unsigned src=0;src<4;++src)for(unsigned dst=0;dst<8;++dst)
    for(unsigned n: {0U,1U,2U,3U,4U,5U,16U,871U,872U,3488U}) {
        std::vector<T> input(src+n);for(auto &v:input)v.ch1=uint16_t(r());
        std::vector<uint8_t> output(dst+n+1,0xab),expected=output;
        for(unsigned i=0;i<n;++i)expected[dst+i]=uint8_t(input[src+i].ch1);
        assert(scope_pack8::pack(output.data()+dst,input.data()+src,n)==n);
        assert(output==expected);++cases;
    }
    return cases;
}
int main() {
    unsigned cases=check<Single>()+check<Pair>();
    alignas(4) Single s[4];alignas(4) uint8_t out[4];
    for(unsigned x=0;x<65536;++x)for(unsigned p=0;p<4;++p) {
        for(auto &v:s)v.ch1=0xabcd;s[p].ch1=uint16_t(x);
        scope_pack8::pack(out,s,4);for(unsigned i=0;i<4;++i)assert(out[i]==uint8_t(s[i].ch1));++cases;
    }
    std::cout<<"PASS "<<cases<<" packing cases; full uint16 range, alignments, tails and pair fallback\n";
}

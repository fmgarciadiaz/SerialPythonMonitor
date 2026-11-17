#include "frame_copy.h"
#include <cassert>
#include <iostream>
#include <random>
#include <vector>
int main() {
    std::mt19937 random(0x22334455);unsigned cases=0;
    for(unsigned sa=0;sa<8;++sa)for(unsigned da=0;da<8;++da)for(unsigned trial=0;trial<64;++trial) {
        std::vector<uint8_t> source(sa+992),destination(da+992+1,0xab),expected=destination;
        for(auto &b:source)b=uint8_t(random());
        std::memcpy(expected.data()+da,source.data()+sa,992);
        scope_frame_copy::copy(destination.data()+da,source.data()+sa);
        assert(destination==expected);++cases;
    }
    std::cout<<"PASS "<<cases<<" byte-exact frames, all alignments, guarded destination\n";
}

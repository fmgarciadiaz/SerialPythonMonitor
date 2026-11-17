#include <cassert>
#include <cstdint>
#include <iostream>
#include <vector>
#define scope_bench baseline_bench
#include "baseline_protocol.h"
#undef scope_bench
#include "candidate_protocol.h"
int main() {
    uint64_t cases=0;
    const uint32_t sequences[]={0,1,0x7fffffffU,0xfffffffeU};
    for(unsigned alignment=0;alignment<8;++alignment)for(auto seq:sequences) {
        std::vector<uint8_t> storage(alignment+baseline_bench::BLOCK_BYTES);
        auto *p=storage.data()+alignment;
        baseline_bench::frame(p,baseline_bench::PING,seq);baseline_bench::seal(p);
        assert(baseline_bench::valid_ping(p) && scope_bench::valid_ping(p));++cases;
        for(unsigned pos=0;pos<baseline_bench::BLOCK_BYTES;++pos)for(unsigned bit=0;bit<8;++bit) {
            const auto old=p[pos];p[pos]^=uint8_t(1U<<bit);
            assert(baseline_bench::valid_ping(p)==scope_bench::valid_ping(p));++cases;
            if(pos<baseline_bench::BLOCK_BYTES-4) {
                baseline_bench::seal(p);
                assert(baseline_bench::valid_ping(p)==scope_bench::valid_ping(p));++cases;
            }
            p[pos]=old;baseline_bench::seal(p);
        }
    }
    std::cout<<"PASS "<<cases<<" full-frame equivalence cases, aligned/unaligned and CRC-resealed corruption\n";
}

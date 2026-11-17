#include <cassert>
#include <cstdint>
#include <iostream>
#include <random>
#include <vector>
#include "pcm_copy.h"
static bool baseline(const uint8_t *p,unsigned n) {
    bool valid=true;
    for(unsigned i=0;i<n;++i)if((uint16_t(p[2*i])|(uint16_t(p[2*i+1])<<8))>4095)valid=false;
    return valid;
}
int main() {
    uint64_t checked=0;std::mt19937 random(0x50434d20);
    for(unsigned alignment=0;alignment<8;++alignment) {
        std::vector<uint8_t> pair(alignment+4);auto *p=pair.data()+alignment;
        for(unsigned value=0;value<65536;++value)for(unsigned pos=0;pos<2;++pos) {
            p[0]=p[2]=0xff;p[1]=p[3]=0x0f;
            p[pos*2]=uint8_t(value);p[pos*2+1]=uint8_t(value>>8);
            assert(scope_wav_copy::valid_codes(p,2)==baseline(p,2));++checked;
        }
        for(unsigned n=0;n<=480;++n) {
            std::vector<uint8_t> input(alignment+2*n+1);p=input.data()+alignment;
            std::vector<uint16_t> expected(n),destination(n+2,0xabcd);
            for(unsigned i=0;i<n;++i) {
                expected[i]=uint16_t(random()&4095);p[2*i]=uint8_t(expected[i]);p[2*i+1]=uint8_t(expected[i]>>8);
            }
            assert(scope_wav_copy::valid_codes(p,n)==baseline(p,n));++checked;
            scope_wav_copy::copy_codes(destination.data()+1,p,n);
            assert(destination.front()==0xabcd && destination.back()==0xabcd);
            for(unsigned i=0;i<n;++i)assert(destination[i+1]==expected[i]);
            for(unsigned i=0;i<n;++i) {
                auto old=p[2*i+1];p[2*i+1]=uint8_t(old|0x10);
                assert(!scope_wav_copy::valid_codes(p,n));assert(!baseline(p,n));++checked;
                p[2*i+1]=old;
            }
        }
    }
    std::cout<<"PASS "<<checked<<" validations; exact copy and destination canaries\n";
}

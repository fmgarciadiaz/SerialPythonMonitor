#include <cstddef>
#include <cstdint>
#include "ping_words.h"
extern "C" __attribute__((noinline,optimize("O2"))) bool baseline(const uint8_t *p,const uint32_t *masks,uint32_t seed,std::size_t count) {
    for(std::size_t i=0;i<count;++i) {
        uint32_t actual;__builtin_memcpy(&actual,p+i*4,4);
#if __BYTE_ORDER__ != __ORDER_LITTLE_ENDIAN__
        actual=__builtin_bswap32(actual);
#endif
        if(actual!=(seed^masks[i]))return false;
    }
    return true;
}
extern "C" __attribute__((noinline,optimize("O2"))) bool candidate(const uint8_t *p,const uint32_t *masks,uint32_t seed,std::size_t count) {
    return scope_ping_words::matches(p,masks,seed,count);
}

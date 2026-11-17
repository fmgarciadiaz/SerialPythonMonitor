#pragma once
#include <cstdint>
#include <cstddef>
namespace scope_ping_words {
// Fast path requires alignment and little-endian words. Other addresses retain
// the exact byte-copy path; every payload word is still checked after CRC.
#if defined(__GNUC__) && !defined(__clang__)
__attribute__((optimize("O2")))
#endif
inline bool matches(const uint8_t *p,const uint32_t *masks,uint32_t seed,std::size_t count) {
#if defined(__GNUC__) && __BYTE_ORDER__ == __ORDER_LITTLE_ENDIAN__
    if((reinterpret_cast<uintptr_t>(p)&3U)==0) {
        typedef uint32_t AliasWord __attribute__((may_alias));
        const auto *words=reinterpret_cast<const AliasWord *>(p);
        std::size_t i=0;
        for(;count-i>=4;i+=4) {
            const uint32_t mismatch=(words[i]^masks[i]^seed) |
                (words[i+1]^masks[i+1]^seed) |
                (words[i+2]^masks[i+2]^seed) |
                (words[i+3]^masks[i+3]^seed);
            if(mismatch)return false;
        }
        for(;i<count;++i)if(words[i]!=(seed^masks[i]))return false;
        return true;
    }
#endif
    for(std::size_t i=0;i<count;++i) {
        uint32_t actual;__builtin_memcpy(&actual,p+i*4,4);
#if __BYTE_ORDER__ != __ORDER_LITTLE_ENDIAN__
        actual=__builtin_bswap32(actual);
#endif
        if(actual!=(seed^masks[i]))return false;
    }
    return true;
}
}

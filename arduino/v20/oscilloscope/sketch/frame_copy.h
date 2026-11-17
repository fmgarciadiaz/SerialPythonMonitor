#pragma once
#include <cstdint>
#include <cstring>
namespace scope_frame_copy {
constexpr unsigned bytes=992;
// Disjoint, CPU-owned frame and SPI scratch. Release the source only after this
// returns, exactly as with memcpy. Unaligned/non-GNU callers retain memcpy.
#if defined(__GNUC__) || defined(__clang__)
__attribute__((always_inline))
#endif
inline void copy(uint8_t *destination,const uint8_t *source) {
#if defined(__GNUC__)
    if(((reinterpret_cast<uintptr_t>(destination)|reinterpret_cast<uintptr_t>(source))&3U)==0) {
        typedef uint32_t AliasWord __attribute__((may_alias));
        auto *d=reinterpret_cast<AliasWord *>(destination);
        const auto *s=reinterpret_cast<const AliasWord *>(source);
        for(unsigned i=0;i<bytes/4;i+=4) {
            const uint32_t a=s[i],b=s[i+1],c=s[i+2],e=s[i+3];
            d[i]=a;d[i+1]=b;d[i+2]=c;d[i+3]=e;
        }
        return;
    }
#endif
    std::memcpy(destination,source,bytes);
}
}

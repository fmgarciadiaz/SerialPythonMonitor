#pragma once
#include <cstddef>
#include <cstdint>
#include <type_traits>
namespace scope_pack8 {
template<class Sample>
#if defined(__GNUC__) || defined(__clang__)
__attribute__((always_inline))
#endif
inline unsigned pack(uint8_t *destination,const Sample *samples,unsigned count) {
    unsigned i=0;
#if defined(__GNUC__) && __BYTE_ORDER__ == __ORDER_LITTLE_ENDIAN__
    if constexpr(std::is_standard_layout<Sample>::value && sizeof(Sample)==2 && offsetof(Sample,ch1)==0 && sizeof(samples[0].ch1)==2) {
        if(((reinterpret_cast<uintptr_t>(destination)|reinterpret_cast<uintptr_t>(samples))&3U)==0) {
            typedef uint32_t AliasWord __attribute__((may_alias));
            auto *out=reinterpret_cast<AliasWord *>(destination);
            const auto *input=reinterpret_cast<const AliasWord *>(samples);
            for(;count-i>=4;i+=4) {
                const uint32_t a=input[i/2],b=input[i/2+1];
                out[i/4]=(a&0xffU)|((a>>8)&0xff00U)|((b<<16)&0xff0000U)|((b<<8)&0xff000000U);
            }
        }
    }
#endif
    for(;i<count;++i)destination[i]=uint8_t(samples[i].ch1);
    return count;
}
}

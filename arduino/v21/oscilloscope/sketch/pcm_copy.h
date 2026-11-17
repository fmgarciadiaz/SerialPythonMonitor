#pragma once
#include <cstdint>

namespace scope_wav_copy {
#if defined(__GNUC__) || defined(__clang__)
#define WAV_COPY_INLINE inline __attribute__((always_inline))
#else
#define WAV_COPY_INLINE inline
#endif
WAV_COPY_INLINE bool valid_codes(const uint8_t *p,unsigned count) {
    unsigned i=0;
#if defined(__BYTE_ORDER__) && __BYTE_ORDER__ == __ORDER_LITTLE_ENDIAN__
    if((reinterpret_cast<uintptr_t>(p)&3U)==0) {
        const auto *aligned=static_cast<const uint8_t *>(__builtin_assume_aligned(p,4));
        for(;i+1<count;i+=2) {
            uint32_t pair;__builtin_memcpy(&pair,aligned+2*i,sizeof(pair));
            if(pair&0xf000f000U)return false;
        }
    }
#endif
    for(;i<count;++i)
        if((uint16_t(p[2*i])|(uint16_t(p[2*i+1])<<8))>4095)return false;
    return true;
}

// Caller guarantees disjoint RX and inactive PCM buffers. Validate the entire
// chunk before calling this function; descriptor publication remains separate.
WAV_COPY_INLINE void copy_codes(uint16_t *destination,const uint8_t *source,unsigned count) {
    if(!count)return;
#if defined(__BYTE_ORDER__) && __BYTE_ORDER__ == __ORDER_LITTLE_ENDIAN__
    __builtin_memcpy(destination,source,count*sizeof(uint16_t));
#else
    for(unsigned i=0;i<count;++i)
        destination[i]=uint16_t(source[2*i])|(uint16_t(source[2*i+1])<<8);
#endif
}
#undef WAV_COPY_INLINE
}

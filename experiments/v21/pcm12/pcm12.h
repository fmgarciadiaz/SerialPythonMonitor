#pragma once
#include <cstddef>
#include <cstdint>

namespace scope_pcm12 {
constexpr unsigned max_points = 640;
inline unsigned bytes(unsigned count) { return (count * 12U + 7U) / 8U; }

inline bool unpack(uint16_t *destination, const uint8_t *source,
                   unsigned count, std::size_t size) {
    if (!count || count > max_points || size != bytes(count)) return false;
    if ((count & 1U) && (source[size-1] & 0xf0U)) return false;
    unsigned i = 0;
    for (; i + 1 < count; i += 2) {
        const unsigned at = (i / 2U) * 3U;
        destination[i] = uint16_t(source[at]) | (uint16_t(source[at+1] & 15U) << 8);
        destination[i+1] = uint16_t(source[at+1] >> 4) | (uint16_t(source[at+2]) << 4);
    }
    if (i < count) destination[i] = uint16_t(source[size-2]) | (uint16_t(source[size-1]) << 8);
    return true;
}
}

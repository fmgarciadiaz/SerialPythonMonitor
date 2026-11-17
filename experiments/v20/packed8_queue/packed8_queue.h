#pragma once
#include <cstddef>
#include <cstdint>
#include <cstring>

namespace scope_packed8_queue {
inline bool active(unsigned bits, unsigned channels, unsigned ticks, std::size_t pairs) {
    return bits == 8 && channels == 1 && (ticks == 66 || ticks == 67) && pairs == 3488;
}

// The caller publishes output only on success. uint32_t arithmetic wraps by design.
template<bool Copy>
#if defined(__GNUC__) && !defined(__clang__)
__attribute__((optimize("O3")))
#endif
inline bool validate(const uint16_t* adc, const uint32_t* ts, std::size_t count,
                     uint32_t period, bool have_previous, uint32_t previous, uint8_t* out) {
    if (!count || !period) return false;
    uint32_t expected = ts[0];
    uint32_t errors = have_previous ? expected - previous - period : 0U;
    std::size_t i = 0;
    for (; count - i >= 4; i += 4) {
        const uint16_t a = adc[i], b = adc[i + 1], c = adc[i + 2], d = adc[i + 3];
        errors |= (uint32_t(a) | b | c | d) & ~255U;
        errors |= ts[i] ^ expected; expected += period;
        errors |= ts[i + 1] ^ expected; expected += period;
        errors |= ts[i + 2] ^ expected; expected += period;
        errors |= ts[i + 3] ^ expected; expected += period;
        if constexpr (Copy) {
            const uint8_t bytes[4] = {uint8_t(a), uint8_t(b), uint8_t(c), uint8_t(d)};
            // memcpy avoids alignment and aliasing UB; compilers can emit a word store.
            std::memcpy(out + i, bytes, sizeof bytes);
        }
    }
    for (; i < count; ++i) {
        errors |= uint32_t(adc[i]) & ~255U;
        errors |= ts[i] ^ expected;
        if constexpr (Copy) out[i] = uint8_t(adc[i]);
        expected += period;
    }
    return errors == 0;
}
}

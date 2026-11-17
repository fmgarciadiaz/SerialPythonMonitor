#pragma once
#include <cstdint>

namespace wav_current_candidate {
constexpr std::uint32_t slots = 30;
constexpr std::uint32_t points = 480;
constexpr std::uint32_t slot_bytes = points * sizeof(std::uint16_t);

// Precondition: base is the real contiguous PCM allocation, whose complete
// slots*slot_bytes range fits in uint32_t without wrapping (STM32 SRAM).
// length(slot) reads the live descriptor; no snapshot/copy of all lengths.
template <class DescriptorLength>
inline int current(std::uint32_t address, std::uint32_t remaining,
                   std::uint32_t base, std::uint32_t neutral,
                   DescriptorLength length) {
    if (address == neutral) return -2;
    if (address < base) return -1;
    const std::uint32_t offset = address - base;
    if (offset >= slots * slot_bytes || remaining > slot_bytes ||
        offset % sizeof(std::uint16_t) != 0) return -1;
    const std::uint32_t slot = offset / slot_bytes;
    const std::uint32_t within = offset % slot_bytes;
    return within + remaining == length(slot) ? static_cast<int>(slot) : -1;
}
} // namespace wav_current_candidate

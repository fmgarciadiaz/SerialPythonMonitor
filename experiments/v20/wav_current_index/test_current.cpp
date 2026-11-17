#include "current_index.h"
#include <array>
#include <cstdlib>
#include <iostream>
#include <random>

using Lengths = std::array<std::uint32_t, 30>;
constexpr std::uint32_t base = 0x20000000;
constexpr std::uint32_t neutral = base + 0x10000;
constexpr std::uint32_t bytes = 960;
static std::uint64_t checks = 0;

// Unchanged loop/conditions from wav_dma.h current(); only hardware reads and
// pointer addresses are injected as values for the host oracle.
static int baseline(std::uint32_t address, std::uint32_t remaining,
                    std::uint32_t data, std::uint32_t guard, const Lengths &nodes) {
    if(address==guard) return -2;
    for(unsigned i=0;i<30;++i) {
        const std::uint32_t begin=data+i*480*sizeof(std::uint16_t);
        if(address>=begin && address<begin+480*sizeof(std::uint16_t) &&
           remaining<=480*sizeof(std::uint16_t) && (address-begin)%sizeof(std::uint16_t)==0 &&
           address-begin+remaining==nodes[i]) return int(i);
    }
    return -1;
}

static void compare(std::uint32_t address, std::uint32_t remaining,
                    const Lengths &lengths, std::uint32_t guard = neutral) {
    const int expected = baseline(address, remaining, base, guard, lengths);
    unsigned reads = 0;
    const int actual = wav_current_candidate::current(address, remaining, base, guard,
        [&](unsigned slot) {
            if (slot >= lengths.size()) std::abort();
            ++reads;
            return lengths[slot];
        });
    ++checks;
    if (actual != expected || reads > 1 || (address == guard && reads != 0)) {
        std::cerr << "Mismatch address=" << address << " remaining=" << remaining
                  << " guard=" << guard << " expected=" << expected
                  << " actual=" << actual << " reads=" << reads << '\n';
        std::exit(1);
    }
}

int main() {
    Lengths lengths{};
    // Exhaust every byte address (even and odd), all slots/boundaries and every
    // remaining value 0..960 for full, short/zero, and malformed descriptors.
    for (unsigned profile = 0; profile < 3; ++profile) {
        for (unsigned slot = 0; slot < lengths.size(); ++slot)
            lengths[slot] = profile == 0 ? bytes : profile == 1 ? slot * 32 :
                slot % 3 == 0 ? 961 : slot % 3 == 1 ? 1918 : UINT32_MAX;
        for (std::uint32_t offset = 0; offset < 30 * bytes; ++offset)
            for (std::uint32_t remaining = 0; remaining <= bytes; ++remaining)
                compare(base + offset, remaining, lengths);
    }
    // Every descriptor length in the attainable equality range, plus all short
    // lengths, at each slot's first/middle/last halfword and odd-byte edges.
    constexpr std::array<std::uint32_t, 8> within{0, 1, 2, 478, 479, 480, 958, 959};
    for (unsigned slot = 0; slot < lengths.size(); ++slot) {
        for (std::uint32_t length = 0; length <= 1918; ++length) {
            lengths[slot] = length;
            for (auto offset : within) {
                compare(base + slot * bytes + offset, 0, lengths);
                compare(base + slot * bytes + offset, 960, lengths);
                if (length >= offset && length - offset <= bytes) {
                    const auto remaining = length - offset;
                    compare(base + slot * bytes + offset, remaining, lengths);
                    if (remaining) compare(base + slot * bytes + offset, remaining - 1, lengths);
                    compare(base + slot * bytes + offset, remaining + 1, lengths);
                }
            }
        }
    }
    constexpr std::array<std::uint32_t, 12> addresses{
        0, base-1, base-2, base, base+1, base+29*bytes,
        base+30*bytes-1, base+30*bytes, base+30*bytes+1, neutral, UINT32_MAX-1, UINT32_MAX};
    constexpr std::array<std::uint32_t, 8> remaining_values{0, 1, 2, 959, 960, 961, 65535, UINT32_MAX};
    // Neutral must win even inside data (aligned/odd), or outside either end.
    for (auto guard : addresses)
        for (auto remaining : remaining_values) {
            compare(guard, remaining, lengths, guard);
            for (auto address : addresses) compare(address, remaining, lengths, guard);
        }
    std::mt19937 rng(0x57415620);
    for (unsigned n = 0; n < 1000000; ++n) {
        for (auto &length : lengths) length = static_cast<std::uint32_t>(rng());
        const auto address = n % 2 ? static_cast<std::uint32_t>(rng()) : base + rng() % (30*bytes+2) - 1;
        const auto remaining = n % 3 ? rng() % 963 : static_cast<std::uint32_t>(rng());
        compare(address, remaining, lengths, n % 7 ? neutral : address);
    }
    std::cout << "PASS " << checks << " baseline comparisons; at most one descriptor read\n";
}

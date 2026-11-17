#include "current_index.h"
#include <algorithm>
#include <array>
#include <chrono>
#include <cstdint>
#include <iostream>
#include <random>
#include <vector>

using Lengths = std::array<std::uint32_t, 30>;
constexpr std::uint32_t base = 0x20000000, neutral = base + 0x10000;
struct Input { std::uint32_t address, remaining; };

__attribute__((noinline)) static int baseline(const Input &input, const Lengths &nodes) {
    const auto address = input.address, remaining = input.remaining;
    if(address==neutral) return -2;
    for(unsigned i=0;i<30;++i) {
        const std::uint32_t begin=base+i*480*sizeof(std::uint16_t);
        if(address>=begin && address<begin+480*sizeof(std::uint16_t) &&
           remaining<=480*sizeof(std::uint16_t) && (address-begin)%sizeof(std::uint16_t)==0 &&
           address-begin+remaining==nodes[i]) return int(i);
    }
    return -1;
}
__attribute__((noinline)) static int candidate(const Input &input, const Lengths &nodes) {
    return wav_current_candidate::current(input.address, input.remaining, base, neutral,
                                         [&](unsigned slot) { return nodes[slot]; });
}

int main() {
    Lengths lengths{};
    lengths.fill(960);
    std::mt19937 rng(0x57415620);
    std::vector<Input> inputs(65536);
    for (auto &input : inputs) {
        const auto offset = static_cast<std::uint32_t>(rng() % 480) * 2;
        input = {base + static_cast<std::uint32_t>(rng() % 30) * 960 + offset, 960-offset};
    }
    // 75% valid uniformly distributed slots; invalid alignment, outside, neutral.
    for (unsigned i = 0; i < inputs.size(); i += 12) {
        ++inputs[i].address;
        inputs[i+1].address = base + 30*960;
        inputs[i+2].address = neutral;
    }
    volatile std::int64_t sink = 0;
    auto measure = [&](auto fn) {
        const auto start = std::chrono::steady_clock::now();
        std::int64_t sum = 0;
        for (unsigned repeat = 0; repeat < 32; ++repeat)
            for (const auto &input : inputs) sum += fn(input, lengths);
        sink = sum;
        const auto end = std::chrono::steady_clock::now();
        return std::chrono::duration<double, std::nano>(end-start).count() / (32*inputs.size());
    };
    std::array<double, 5> old{}, next{};
    for (unsigned i = 0; i < old.size(); ++i) {
        if (i % 2) { next[i] = measure(candidate); old[i] = measure(baseline); }
        else { old[i] = measure(baseline); next[i] = measure(candidate); }
    }
    std::sort(old.begin(), old.end());
    std::sort(next.begin(), next.end());
    std::cout << "Host median ns/call baseline=" << old[2] << " candidate=" << next[2]
              << " checksum=" << sink << " (native only, no MCU margin evidence)\n";
}

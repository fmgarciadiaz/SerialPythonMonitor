#pragma once
#include <cstdint>

namespace scope_prefetch {
// Worker-owned FIFO. No semaphore or DMA ownership is changed by this helper.
// The caller serializes reserve() and request_barrier() with output_lock.
class NodeLeases {
    uint32_t ids_[2] = {};
    unsigned head_ = 0, count_ = 0;
    bool barrier_ = false;
public:
    unsigned size() const { return count_; }
    bool may_reserve() const { return !barrier_ && count_ < 2; }
    bool may_reconfigure() const { return barrier_ && count_ == 0; }
    void request_barrier() { barrier_ = true; }
    bool reserve(uint32_t id) {
        if (!may_reserve()) return false;
        ids_[(head_ + count_) % 2] = id;
        ++count_;
        return true;
    }
    // Call only with a validated physical-completion record, in wire order.
    // A rejected completion must fail-stop; it must never return an empty slot.
    bool complete(uint32_t id, bool physical_success) {
        if (!physical_success || !count_ || ids_[head_] != id) return false;
        head_ = (head_ + 1) % 2;
        --count_;
        return true;
    }
    bool reset_after_barrier() {
        if (!may_reconfigure()) return false;
        head_ = 0;
        barrier_ = false;
        return true;
    }
};

// Diagnostic cadence, deliberately separate from the old take-to-release time.
// Timestamp at EOT in the SPI owner, never when the worker consumes its credit.
class EotCadence {
    uint32_t epoch_ = 0, previous_ = 0, interval_ = 0;
    bool valid_ = false;
public:
    uint32_t observe(uint32_t epoch, uint32_t cycles) {
        interval_ = valid_ && epoch == epoch_ ? cycles - previous_ : 0;
        epoch_ = epoch;
        previous_ = cycles;
        valid_ = true;
        return interval_;
    }
};
}

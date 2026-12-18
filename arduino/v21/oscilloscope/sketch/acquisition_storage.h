#pragma once
#include <new>
#include "scope_protocol.h"
#include "native_profiles.h"
#include "frame_buffer.h"

namespace scope_storage {
constexpr unsigned slots = 4;
constexpr unsigned max_slots = 40;
struct SingleSample { uint16_t ch1; };
struct Node {
    uint32_t index, timestamp;
    ChannelPair *samples;
    SingleSample *single_samples;
};
struct FastSingleSamples {
    SingleSample samples[max_slots][3488U];
    Node nodes[max_slots];
};
struct HighSingleSamples {
    SingleSample samples[16U][SCOPE_NATIVE_MAX_SINGLE];
    Node nodes[16U];
};
struct SingleMemory {
    using Samples = SingleSample[max_slots * 3584U];
    alignas(32) uint16_t adc[SCOPE_NATIVE_MAX_SINGLE * 2U];
    alignas(32) uint32_t timestamps[SCOPE_NATIVE_MAX_SINGLE * 2U];
    union {
        Samples samples;
        FastSingleSamples fast;
        HighSingleSamples high;
    };
};
static_assert(slots * SCOPE_NATIVE_MAX_SINGLE <=
              sizeof(SingleMemory::Samples) / sizeof(SingleSample),
              "Four-slot single geometry fits its active array");
struct DualMemory {
    alignas(32) uint16_t adc[SCOPE_NATIVE_MAX_DUAL * 4U];
    alignas(32) uint32_t timestamps[SCOPE_NATIVE_MAX_DUAL * 2U];
    ChannelPair samples[16U][SCOPE_NATIVE_MAX_DUAL];
    // Producer/SPI own these until the final physical DMA ACK.
    SampleFrame spi_scratch[2];
    Node nodes[16U];
};
union Memory { SingleMemory single; DualMemory dual; };

// Preserve the original DMA and sample offsets; scratch occupies only the tail.
static_assert(offsetof(DualMemory, adc) == 0U, "Dual ADC offset unchanged");
static_assert(offsetof(DualMemory, timestamps) == sizeof(DualMemory::adc),
              "Dual timestamp DMA offset unchanged");
static_assert(offsetof(DualMemory, samples) == sizeof(DualMemory::adc)+sizeof(DualMemory::timestamps),
              "Dual samples offset unchanged and DMA arrays do not overlap");
static_assert(offsetof(DualMemory, spi_scratch) == offsetof(DualMemory, samples)+sizeof(DualMemory::samples),
              "Dual SPI scratch follows all DMA and sample storage");
static_assert(offsetof(DualMemory, spi_scratch) % alignof(SampleFrame) == 0U,
              "Dual SPI scratch alignment");
static_assert(alignof(DualMemory) >= alignof(SampleFrame), "Dual arena frame alignment");
static_assert(sizeof(SampleFrame) == scope_bench::BLOCK_BYTES, "No SPI frame padding");
static_assert(sizeof(DualMemory::spi_scratch) == 2U*scope_bench::BLOCK_BYTES,
              "Exactly two dual pipeline scratch frames");
static_assert(sizeof(DualMemory) <= sizeof(SingleMemory), "Dual scratch fits existing union arena");
static_assert(sizeof(Memory) == sizeof(SingleMemory), "SPI scratch must not increase Memory size");

struct Storage {
    Memory memory;
    Node queue[slots];
    uint16_t *adc;
    uint32_t *timestamps;
    // Producer/consumer supply an index below the confirmed active capacity.
    Node &at(unsigned index,unsigned active_slots, bool compact_single) {
        if(!compact_single) return memory.dual.nodes[index];
        if(active_slots==max_slots) {
            return memory.single.fast.nodes[index];
        }
        if(active_slots==16U) return memory.single.high.nodes[index];
        return queue[index];
    }
    // Caller stops both DMA channels and the producer, and owns no borrowed
    // queue slot. Placement construction changes union lifetime, without heap.
    bool bind(bool compact_single,unsigned active_slots=slots,unsigned pairs=SCOPE_NATIVE_MAX_SINGLE) {
        if(active_slots!=slots && active_slots!=max_slots && active_slots!=16U) return false;
        if(compact_single) {
            if(!pairs || pairs>SCOPE_NATIVE_MAX_SINGLE ||
               (active_slots==max_slots && pairs>3488U)) return false;
        } else if(active_slots==max_slots) return false;
        if (compact_single) {
            auto *m = new (&memory.single) SingleMemory;
            adc=m->adc; timestamps=m->timestamps;
            if(active_slots==max_slots) {
                auto *fast=new (&m->fast) FastSingleSamples;
                for(unsigned i=0;i<max_slots;++i) {
                    fast->nodes[i].single_samples=fast->samples[i];
                    fast->nodes[i].samples=nullptr;
                }
            } else if(active_slots==16U) {
                auto *high=new (&m->high) HighSingleSamples;
                for(unsigned i=0;i<16U;++i) {
                    high->nodes[i].single_samples=high->samples[i];
                    high->nodes[i].samples=nullptr;
                }
            } else {
                // Taking pointers into an inactive anonymous-union array is
                // not the assignment rule that starts its lifetime. Construct
                // this variant explicitly, just like the fast variant above.
                auto *samples=new (&m->samples) SingleMemory::Samples;
                for(unsigned i=0;i<slots;++i) {
                    queue[i].single_samples=samples+i*pairs;
                    queue[i].samples=nullptr;
                }
            }
        } else {
            auto *m = new (&memory.dual) DualMemory;
            adc=m->adc; timestamps=m->timestamps;
            for(unsigned i=0;i<active_slots;++i) {
                m->nodes[i].samples=m->samples[i]; m->nodes[i].single_samples=nullptr;
            }
        }
        return true;
    }
};
static_assert(SCOPE_NATIVE_MAX_DUAL >= 3584U, "Legacy pair-backed CH1 fits");
static_assert(sizeof(DualMemory::timestamps) >= 4096U*sizeof(uint32_t)+sizeof(Packet),
              "Legacy UART timestamp nodes and scratch fit");
}

static_assert(sizeof(scope_storage::FastSingleSamples) <= sizeof(scope_storage::SingleMemory::samples), "Fast descriptors fit samples union");
static_assert(sizeof(scope_storage::Storage) <= 0x80000U, "Storage fits within 512KB SRAM3");

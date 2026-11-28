"""Build an isolated V21 prefetch source map; never touch the installed sketch."""
from pathlib import Path


def _replace(source, old, new):
    old, new = old.encode(), new.encode()
    if source.count(old) != 1:
        raise ValueError('Unexpected V21 source anchor: ' + old[:80].decode())
    return source.replace(old, new, 1)


def candidate(files):
    files = dict(files)
    a = files['acquisition.h']
    a = _replace(a, 'static uint32_t consumer_started=0;', '''static uint32_t consumer_started=0;
// Worker-only independent borrow cursor. Never rebind while a borrow exists.
static unsigned borrow_slot=0, borrowed=0;''')
    a = _replace(a, '''static Node *take() {
    if(k_sem_take(&full_slots,K_MSEC(100))!=0) return nullptr;
    if(native()) consumer_started=k_cycle_get_32();
    return &storage.at(consumer_slot,QUEUE_SLOTS);
}''', '''static Node *borrow(k_timeout_t timeout) {
    if(borrowed>=2 || k_sem_take(&full_slots,timeout)!=0) return nullptr;
    Node *node=&storage.at(borrow_slot,QUEUE_SLOTS);
    borrow_slot=(borrow_slot+1)%QUEUE_SLOTS; ++borrowed;
    return node;
}
static Node *take() {
    Node *node=borrow(K_MSEC(100));
    if(node && native()) consumer_started=k_cycle_get_32();
    return node;
}
static Node *try_extra() { return borrow(K_NO_WAIT); }''')
    a = _replace(a, '''    if(native()) send_previous=k_cycle_get_32()-consumer_started;
    consumer_slot = (consumer_slot + 1) % QUEUE_SLOTS;''', '''    if(!borrowed) { fail(); return; }
    if(native() && borrowed==1) send_previous=k_cycle_get_32()-consumer_started;
    --borrowed;
    consumer_slot = (consumer_slot + 1) % QUEUE_SLOTS;''')
    a = _replace(a, 'static bool start() {\n    RCC->AHB2ENR1 |= RCC_AHB2ENR1_SRAM3EN;', 'static bool start() {\n    if(borrowed) return false; // Before storage.bind and semaphore reset.\n    RCC->AHB2ENR1 |= RCC_AHB2ENR1_SRAM3EN;')
    a = _replace(a, '    producer_slot = consumer_slot = 0;', '    producer_slot = consumer_slot = borrow_slot = 0;')
    files['acquisition.h'] = a
    s = files['sketch.ino']
    s = _replace(s, 'static uint32_t prepare_us = 0, check_us = 0;', 'static uint32_t prepare_us = 0, check_us = 0;\nstatic uint32_t physical_eot_checked=0;')
    s = _replace(s, '''            result = (fault_sr || fault_dma) ? -EIO :''', '''            physical_eot_checked=k_cycle_get_32(); // immediately before testing EOT
            result = (fault_sr || fault_dma) ? -EIO :''')
    s = _replace(s, '#include "wav.h"', '#include "wav.h"\n#include "node_leases.h"')
    s = _replace(s, 'static k_sem frame_available, frame_sent, spi40_free, spi40_node_sent;', '''static k_sem frame_available, frame_sent, spi40_free, spi40_node_sent;
struct PrefetchEot { uint32_t node, cycles; };
K_MSGQ_DEFINE(prefetch_eots, sizeof(PrefetchEot), 2, 4);
static scope_prefetch::EotCadence prefetch_cadence; // SPI owner only
static uint32_t prefetch_interval=0;
static bool prefetch_active=false; // output_lock protects routing at boundaries
static bool prefetch_target() {
    return acquisition::native() && acquisition::single() && acquisition::bits==8 &&
        acquisition::period==67U && acquisition::node_pairs()==3488U && word_transport();
}''')
    s = _replace(s, 'static void output_worker(void *, void *, void *) {', '''// Only this worker owns the leases and acquisition borrow cursor. The output
// lock linearizes each reservation against accepted reconfiguration/switches.
static void prefetch_worker(unsigned &write) {
    scope_prefetch::NodeLeases leases;
    for (;;) {
        PrefetchEot eot;
        while(k_msgq_get(&prefetch_eots,&eot,K_NO_WAIT)==0) {
            if(!leases.complete(eot.node,true)) { acquisition::fail(); ready=false; return; }
            acquisition::release();
        }
        if(!ready) return;
        k_mutex_lock(&output_lock,K_FOREVER);
        const bool barrier=settings.pending() || output_switch.pending() || !prefetch_target();
        if(barrier) leases.request_barrier();
        acquisition::Node *node=nullptr;
        if(!barrier && leases.may_reserve()) {
            node=acquisition::try_extra();
            if(node && !leases.reserve(node->index)) { acquisition::fail(); ready=false; }
        }
        k_mutex_unlock(&output_lock);
        if(!ready) return;
        if(node) {
            for(unsigned offset=0;offset<acquisition::node_pairs();) {
                // Never wait indefinitely after a physical failure.
                while(k_sem_take(&spi40_free,K_MSEC(10))!=0) if(!ready) return;
                auto *frame=frame_slot(write);
                const unsigned count=min(872U,unsigned(acquisition::node_pairs()-offset));
                build_samples(frame->bytes,node,offset,count); offset+=count;
                sample_ready[write]=frame;
                spi40_last[write]=offset==acquisition::node_pairs();
                write=(write+1U)%FRAME_SLOTS;
                k_sem_give(&frame_available);
            }
            continue;
        }
        if(!leases.size()) return; // No completion can arrive without a lease.
        // A bounded wait consumes completions while nodes are retained; no
        // full_slots wait can deadlock against the SPI owner.
        if(k_msgq_get(&prefetch_eots,&eot,K_MSEC(10))==0) {
            if(!leases.complete(eot.node,true)) { acquisition::fail(); ready=false; return; }
            acquisition::release();
        }
    }
}
static void output_worker(void *, void *, void *) {''')
    s = _replace(s, '''        k_mutex_unlock(&output_lock);
        auto *node = acquisition::take();''', '''        const bool use_prefetch=prefetch_target() && output_mode==scope_control::SPI &&
            !output_switch.pending() && !settings.pending();
        prefetch_active=use_prefetch;
        k_mutex_unlock(&output_lock);
        if(use_prefetch) {
            prefetch_worker(spi40_write);
            if(!ready) for(;;) k_sleep(K_MSEC(100));
            k_mutex_lock(&output_lock,K_FOREVER);
            prefetch_active=false;
            k_mutex_unlock(&output_lock);
            k_yield();
            continue; // Drained: never execute common release for these nodes.
        }
        auto *node = acquisition::take();''')
    s = _replace(s, '        seal(packet);\n    }\n    return half;', '''#if !defined(SCOPE_STACK_DIAGNOSTICS)
        // Private candidate changes field 108 to EOT-to-EOT cycles for target.
        if(have_samples && half.source==scope_batch2::Source::Word && prefetch_active)
            put32(packet+108,prefetch_interval);
#endif
        seal(packet);
    }
    return half;''')
    s = _replace(s, '    batch_dma_word=word_transport();', '    const bool batch_prefetch=prefetch_active;\n    batch_dma_word=word_transport();')
    s = _replace(s, '    for(unsigned i=0;i<credits.nodes;++i) k_sem_give(&spi40_node_sent);', '''    if(batch_prefetch) {
        for(unsigned i=0;i<2 && ready;++i) {
            if(scope_batch2::node_release_after_physical_success(halves[i])) {
                const PrefetchEot eot{scope_control::get32(tx_batch+i*BLOCK_BYTES+72),physical_eot_checked};
                prefetch_interval=prefetch_cadence.observe(acquisition::epoch,eot.cycles);
                if(k_msgq_put(&prefetch_eots,&eot,K_NO_WAIT)!=0) { acquisition::fail(); ready=false; }
            }
        }
    } else for(unsigned i=0;i<credits.nodes;++i) k_sem_give(&spi40_node_sent);''')
    files['sketch.ino'] = s
    files['node_leases.h'] = Path(__file__).with_name('node_leases.h').read_bytes()
    return files


def deferred_candidate(files):
    """Wake the packer after READY, so packing overlaps the physical SPI batch."""
    result = candidate(files)
    s = result['sketch.ino']
    s = _replace(s, 'static uint32_t physical_eot_checked=0;',
                 'static uint32_t physical_eot_checked=0;\n'
                 'static unsigned prefetch_scratch_credits=0;\n'
                 'static void publish_prefetch_scratch();')
    s = _replace(s, '    publish_ready(true);\n    int result = -EIO;',
                 '    publish_ready(true);\n'
                 '    publish_prefetch_scratch(); // DMA is armed; RF packing overlaps SPI.\n'
                 '    int result = -EIO;')
    s = _replace(s, 'static bool prefetch_active=false; // output_lock protects routing at boundaries',
                 '''static bool prefetch_active=false; // output_lock protects routing at boundaries
static void publish_prefetch_scratch() {
    // SPI owner only. TX already contains copies and never references scratch.
    while(prefetch_scratch_credits) {
        --prefetch_scratch_credits;
        k_sem_give(&spi40_free);
    }
}''')
    s = _replace(s, '            if(scope_batch2::early_slot_release(half)) k_sem_give(&spi40_free);',
                 '''            if(scope_batch2::early_slot_release(half)) {
                if(prefetch_active) ++prefetch_scratch_credits;
                else k_sem_give(&spi40_free);
            }''')
    result['sketch.ino'] = s
    return result


def scratch_only_candidate(files):
    """Keep one-node ownership and native counters; defer only scratch credits."""
    result = dict(files)
    s = result['sketch.ino']
    s = _replace(s, 'static uint32_t prepare_us = 0, check_us = 0;',
                 'static uint32_t prepare_us = 0, check_us = 0;\n'
                 'static unsigned deferred_scratch_credits=0;\n'
                 'static void publish_deferred_scratch();')
    s = _replace(s, '    publish_ready(true);\n    int result = -EIO;',
                 '    publish_ready(true);\n'
                 '    publish_deferred_scratch(); // TX is independent; pack while DMA runs.\n'
                 '    int result = -EIO;')
    s = _replace(s, 'static k_sem frame_available, frame_sent, spi40_free, spi40_node_sent;',
                 '''static k_sem frame_available, frame_sent, spi40_free, spi40_node_sent;
static void publish_deferred_scratch() {
    // SPI owner only. Never return the ADC node here, only copied scratch.
    while(deferred_scratch_credits) {
        --deferred_scratch_credits;
        k_sem_give(&spi40_free);
    }
}''')
    s = _replace(s, '            if(scope_batch2::early_slot_release(half)) k_sem_give(&spi40_free);',
                 '''            if(scope_batch2::early_slot_release(half)) {
                if(acquisition::bits==8 && acquisition::single() &&
                   acquisition::period==67U && acquisition::node_pairs()==3488U)
                    ++deferred_scratch_credits;
                else k_sem_give(&spi40_free);
            }''')
    result['sketch.ino'] = s
    return result

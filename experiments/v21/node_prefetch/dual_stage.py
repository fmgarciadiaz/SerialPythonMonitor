"""Stage private dual rates and queue storage without modifying the V21 pair."""

ADC16_PAIRS = 3456
ADC16_PERIODS = tuple(range(2099, 2089, -1))

PROFILES = {
    8: (3888, (253, 240, 224, 200)),
    10: (4176, (308, 292, 272, 250)),
    12: (4032, (366, 344, 320, 296)),
    14: (3968, (440, 420, 392, 368)),
}


def replace_once(source, old, new):
    if source.count(old) != 1:
        raise ValueError(f'Dual candidate anchor changed: {old!r}')
    return source.replace(old, new, 1)


def add_adc16_ladder(native):
    anchor = f'    {{16, 2, 2099, {ADC16_PAIRS}}},'.encode()
    intermediate = b''.join(f'\n    {{16, 2, {tick}, {ADC16_PAIRS}}},'.encode()
                            for tick in ADC16_PERIODS[1:-1])
    return replace_once(native, anchor, anchor + intermediate)


def candidate(sketch, relay):
    sketch, relay = dict(sketch), dict(relay)
    # After integration, reuse the paired transport and stage only ADC16.
    if b'static inline int scope_dual_trial(' in sketch['high_rate_profile.h']:
        for name in ('high_rate_profile.h', 'native_profiles.h'):
            if sketch[name] != relay[name]:
                raise ValueError(f'Integrated dual policies differ: {name}')
        for files in (sketch, relay):
            files['native_profiles.h'] = add_adc16_ladder(files['native_profiles.h'])
        return sketch, relay
    for files in (sketch, relay):
        native = files['native_profiles.h']
        policy = files['high_rate_profile.h']
        cases = []
        for bits, (pairs, ticks) in PROFILES.items():
            anchor = f'    {{{bits}, 2, {ticks[0]}, {pairs}}},'.encode()
            ladder = b''.join(f'\n    {{{bits}, 2, {tick}, {pairs}}},'.encode() for tick in ticks[1:])
            native = replace_once(native, anchor, anchor + ladder)
            periods = b' || '.join(f'ticks=={tick}U'.encode() for tick in ticks)
            cases.append(f'(bits=={bits}U && pairs=={pairs}U && ('.encode() + periods + b'))')
        files['native_profiles.h'] = add_adc16_ladder(native)
        selector = (b'static inline int scope_dual_trial(unsigned bits,unsigned channels,uint32_t ticks,unsigned pairs) {\n'
                    b'    return channels==2U && (\n        ' + b' ||\n        '.join(cases) + b');\n}\n')
        anchor = b'static inline int scope_spi40('
        policy = replace_once(policy, anchor, selector + anchor)
        anchor = b'    return scope_spi40(bits,channels,ticks,pairs)?40U:'
        files['high_rate_profile.h'] = replace_once(
            policy, anchor, b'    if(scope_dual_trial(bits,channels,ticks,pairs)) return 16U;\n' + anchor)

    relay['cpu_profile.h'] = replace_once(
        relay['cpu_profile.h'], b'    return (bits==10',
        b'    return scope_dual_trial(bits,channels,ticks,pairs) || (bits==10')
    relay['transport_policy.h'] = replace_once(
        relay['transport_policy.h'],
        b'    return scope_high_rate(bits,channels,ticks,pairs)',
        b'    return scope_dual_trial(bits,channels,ticks,pairs) ||\n'
        b'        scope_high_rate(bits,channels,ticks,pairs)')

    source = sketch['acquisition_storage.h']
    source = replace_once(source, b'    ChannelPair samples[slots][SCOPE_NATIVE_MAX_DUAL];',
                          b'    ChannelPair samples[16U][SCOPE_NATIVE_MAX_DUAL];')
    source = replace_once(source, b'    SampleFrame spi_scratch[2];',
                          b'    SampleFrame spi_scratch[2];\n    Node nodes[16U];')
    source = replace_once(source, b'unsigned active_slots=slots) {',
                          b'unsigned active_slots, bool compact_single) {\n'
                          b'        if(!compact_single) return memory.dual.nodes[index];')
    source = replace_once(source, b'        } else if(active_slots!=slots) return false;',
                          b'        } else if(active_slots==max_slots) return false;')
    source = replace_once(source, b'            for(unsigned i=0;i<slots;++i) {\n                queue[i].samples=m->samples[i]; queue[i].single_samples=nullptr;',
                          b'            for(unsigned i=0;i<active_slots;++i) {\n'
                          b'                m->nodes[i].samples=m->samples[i]; m->nodes[i].single_samples=nullptr;')
    sketch['acquisition_storage.h'] = source
    source = sketch['acquisition.h']
    for cursor in (b'producer_slot', b'consumer_slot'):
        old = b'storage.at(' + cursor + b',QUEUE_SLOTS)'
        source = replace_once(source, old, old[:-1] + b',compact_storage())')
    sketch['acquisition.h'] = source
    return sketch, relay


def fault_candidate(sketch, relay):
    from experiments.v21.node_prefetch.extreme8_stage import acquisition_diagnostic

    sketch, relay = acquisition_diagnostic(*candidate(sketch, relay))
    source = sketch['acquisition.h']
    source = replace_once(source, b'static uint32_t consumer_started=0;',
                          b'''static uint32_t consumer_started=0;
struct DualDmaPoll { uint32_t tick, adc_bytes, timestamp_bytes; };
static DualDmaPoll dual_dma_polls[64];
static uint32_t dual_dma_poll_count = 0;''')
    source = replace_once(source, b'        last_poll = current;',
                          b'''        last_poll = current;
        if (bits == 16 && !single() && dual_dma_poll_count < 64U) {
            const uint32_t tick = TIM5->CNT;
            if (!dual_dma_poll_count || tick - dual_dma_polls[dual_dma_poll_count - 1U].tick >= 320000U) {
                dual_dma_polls[dual_dma_poll_count++] = {
                    tick,
                    LL_DMA_GetDestAddress(GPDMA1, LL_DMA_CHANNEL_1) - uint32_t(dmaBuffer),
                    LL_DMA_GetDestAddress(GPDMA1, LL_DMA_CHANNEL_0) - uint32_t(timestampBuffer)
                };
            }
        }''')
    source = replace_once(source, b'    dropped_nodes = fatal_errors = fatal_reason = 0;',
                          b'    dropped_nodes = fatal_errors = fatal_reason = dual_dma_poll_count = 0;')
    start = source.index(b'static bool hardware_error() {')
    end = source.index(b'\nstatic void producer(', start)
    source = source[:start] + b'''static uint32_t hardware_faults() {
    constexpr uint32_t dma_faults = DMA_CSR_DTEF | DMA_CSR_ULEF | DMA_CSR_USEF | DMA_CSR_TOF;
    return ((GPDMA1_Channel0->CSR & dma_faults) ? 0x100U : 0U) |
           ((GPDMA1_Channel1->CSR & dma_faults) ? 0x200U : 0U) |
           ((ADC1->ISR & ADC_ISR_OVR) ? 0x400U : 0U) |
           ((TIM5->SR & TIM_SR_CC1OF) ? 0x800U : 0U);
}
''' + source[end:]
    source = replace_once(source, b'if (hardware_error()) { fail(2); return; }',
                          b'if (const auto faults = hardware_faults()) { fail(2U | faults); return; }')
    source = replace_once(source, b'if (valid && hardware_error()) { valid=false; fatal_reason=5; }',
                          b'if (const auto faults = valid ? hardware_faults() : 0U) { valid=false; fatal_reason=5U | faults; }')
    source = replace_once(source, b'            const uint32_t copying = k_cycle_get_32();',
                          b'''            const uint32_t copying = k_cycle_get_32();
            uint32_t dual_dma_remaining = 0U;
            if (bits == 16 && !single()) {
                const auto adc_remaining = LL_DMA_GetBlkDataLength(GPDMA1, LL_DMA_CHANNEL_1);
                const auto timestamp_remaining = LL_DMA_GetBlkDataLength(GPDMA1, LL_DMA_CHANNEL_0);
                dual_dma_remaining = (adc_remaining << 16U) | timestamp_remaining;
            }''')
    source = replace_once(source, b'            previous_timestamp = timestamps[node_pairs() - 1U];',
                          b'''            if (!valid && bits == 16 && !single()) {
                LL_TIM_DisableCounter(TIM2);
                fatal_reason = 3;
                // Report the first irregular interval in the completed DMA node.
                // Index 0 denotes the boundary from the previous node.
                for (unsigned i = have_timestamp ? 0U : 1U; i < node_pairs(); ++i) {
                    const uint32_t before = i ? timestamps[i - 1U] : previous_timestamp;
                    const uint32_t after = timestamps[i];
                    if (after - before != period) {
                        copy_max = i;
                        poll_max = before;
                        slack_min = after;
                        produced = dual_dma_remaining;
                        fatal_reason |= 0x3000U;
                        break;
                    }
                }
                if (reserved) k_sem_give(&empty_slots);
                fail(fatal_reason); return;
            }
            previous_timestamp = timestamps[node_pairs() - 1U];''')
    sketch['acquisition.h'] = source
    source = sketch['sketch.ino']
    sketch['sketch.ino'] = replace_once(
        source, b'    if(count) {\n        if(acquisition::single()) maxfreq_packing::pack(',
        b'''    if (!count && acquisition::fatal_reason == 0x3003U && acquisition::fatal_errors) {
        put32(frame + 116, acquisition::dual_dma_poll_count);
        for (unsigned i = 0; i < acquisition::dual_dma_poll_count; ++i) {
            const auto &entry = acquisition::dual_dma_polls[i];
            put32(frame + 120 + i*12U, entry.tick);
            put32(frame + 124 + i*12U, entry.adc_bytes);
            put32(frame + 128 + i*12U, entry.timestamp_bytes);
        }
    }
    if(count) {
        if(acquisition::single()) maxfreq_packing::pack(''')
    return sketch, relay

"""Private per-batch relay timing diagnostic; no-client continue paths are unmeasured.

Only completed loop iterations that began with a client and the selected profile
are counted. WAV status changes apply to the following physical batch. This
instrumentation is diagnostic, not a performance or physical acceptance test.
"""

EDITS = (
    (b'static struct ScopeSendQueue send_queue;', b'''static struct ScopeSendQueue send_queue;
struct ScopeTiming { uint64_t samples; double ready, io, verify, total, io_max; };
static struct ScopeTiming scope_timing[3];
static unsigned scope_timing_state;
'''),
    (b'    while (running) {\n        scope_batch2_prepare_tx', b'''    while (running) {
        const double scope_loop_start=now();
        const bool scope_measure=client>=0 && !checker.mode && checker.bits==8 &&
            checker.period==((3488U<<16)|67U);
        const unsigned scope_batch_state=scope_timing_state;
        scope_batch2_prepare_tx'''),
    (b'        DualChecker before=checker;', b'''        const double scope_after_io=now();
        DualChecker before=checker;'''),
    (b'        const ScopeNativeProfile *profile=scope_native_find(checker.bits,checker.period);', b'''        const double scope_after_valid=now();
        for (unsigned scope_half=0;scope_half<2;++scope_half) {
            const uint8_t *scope_frame=rx+scope_half*BLOCK;
            if(get16(scope_frame+6)==12)
                scope_timing_state=get32(scope_frame+40)==40000 && scope_frame[24]>=1 && scope_frame[24]<=2 ? scope_frame[24] : 0;
        }
        const ScopeNativeProfile *profile=scope_native_find(checker.bits,checker.period);'''),
    (b'    }\n    result=0;\ndone:', b'''        if(scope_measure) {
            const double scope_loop_end=now();
            struct ScopeTiming *s=&scope_timing[scope_batch_state];
            const double io=scope_after_io-previous_io;
            ++s->samples; s->ready+=previous_io-scope_loop_start;
            s->io+=io; s->verify+=scope_after_valid-scope_after_io;
            s->total+=scope_loop_end-scope_loop_start;
            if(io>s->io_max) s->io_max=io;
        }
    }
    result=0;
done:
    for(unsigned phase=0;phase<3;++phase) {
        const struct ScopeTiming *s=&scope_timing[phase];
        const double scale=s->samples?1000000.0/(double)s->samples:0.0;
        fprintf(stderr,"SPI_TIMING phase=%s samples=%" PRIu64
                " ready_us_mean=%.3f io_us_mean=%.3f verify_us_mean=%.3f"
                " total_us_mean=%.3f io_us_max=%.3f\\n",
                phase==2?"playing":phase==1?"preparing":"raw",s->samples,s->ready*scale,s->io*scale,
                s->verify*scale,s->total*scale,s->io_max*1000000.0);
    }'''),
)


def candidate(relay):
    result = dict(relay)
    source = result['unoq_config_stream.c']
    for old, new in EDITS:
        if source.count(old) != 1 or new in source:
            raise ValueError('relay timing anchor drift or reapplication')
        source = source.replace(old, new, 1)
    result['unoq_config_stream.c'] = source
    return result


def candidate_2424(relay):
    """Instrument the existing 66-tick profile without changing other paths."""
    result = candidate(relay)
    source = result['unoq_config_stream.c']
    old = b'checker.period==((3488U<<16)|67U)'
    new = b'checker.period==((3488U<<16)|66U)'
    if source.count(old) != 1 or new in source:
        raise ValueError('relay timing profile anchor drift')
    result['unoq_config_stream.c'] = source.replace(old, new, 1)
    return result

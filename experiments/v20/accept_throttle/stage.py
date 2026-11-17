"""Private relay experiment: rate-limit extra-client accept checks at 2.424 MS/s."""
OLD = b'        int incoming=accept(server,NULL,NULL);'
NEW = b'''        // With an active client, poll for extra clients at most every 32
        // batches at 8-bit/66 ticks. Rejection is delayed, never omitted.
        static unsigned scope_accept_tick;
        const bool scope_throttle=client>=0 && !checker.mode && checker.bits==8 &&
            checker.period==((3488U<<16)|66U);
        const bool scope_accept_now=!scope_throttle || !(scope_accept_tick++ & 31U);
        int incoming=scope_accept_now ? accept(server,NULL,NULL) : -1;
        if (!scope_accept_now) errno=EAGAIN;'''

def candidate(relay):
    result = dict(relay)
    source = result['unoq_config_stream.c']
    if source.count(OLD) != 1 or NEW in source:
        raise ValueError('accept anchor drift or reapplication')
    result['unoq_config_stream.c'] = source.replace(OLD, NEW, 1)
    return result

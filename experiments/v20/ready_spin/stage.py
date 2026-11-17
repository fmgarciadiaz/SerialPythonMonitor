"""Private bounded READY spin experiment; keep all edge and timeout checks."""
OLD = b'if(now()<spin_until) { sched_yield(); continue; }'
NEW = b'if(now()<spin_until) { continue; }'

def candidate(relay):
    result = dict(relay)
    source = result['base_verifier.c']
    if source.count(OLD) != 1 or NEW in source:
        raise ValueError('READY spin anchor drift or reapplication')
    result['base_verifier.c'] = source.replace(OLD, NEW, 1)
    return result

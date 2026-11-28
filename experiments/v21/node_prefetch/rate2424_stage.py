"""Extend the installed 67-tick optimizations to the 66-tick profile privately."""


def candidate(sketch, relay):
    sketch, relay = dict(sketch), dict(relay)
    source = sketch['sketch.ino']
    old = b'acquisition::period==67U && acquisition::node_pairs()==3488U'
    if source.count(old) != 1:
        raise ValueError('Unexpected firmware baseline')
    sketch['sketch.ino'] = source.replace(old, b'(acquisition::period==67U || acquisition::period==66U) && acquisition::node_pairs()==3488U', 1)
    source = relay['unoq_config_stream.c']
    for old, new in (
        (b'checker.period==((3488U<<16)|67U)', b'(checker.period==((3488U<<16)|67U) || checker.period==((3488U<<16)|66U))'),
        (b'profile->ticks==67 && profile->node_pairs==3488', b'(profile->ticks==67 || profile->ticks==66) && profile->node_pairs==3488'),
    ):
        if source.count(old) != 1:
            raise ValueError('Unexpected relay baseline')
        source = source.replace(old, new, 1)
    relay['unoq_config_stream.c'] = source
    return sketch, relay

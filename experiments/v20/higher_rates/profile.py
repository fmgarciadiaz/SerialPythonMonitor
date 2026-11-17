"""Pure in-memory staging of private rate experiments; no deployment."""
import hashlib

CANDIDATES = ((8, 66, 3488), (8, 67, 3488), (10, 112, 5568),
              (10, 114, 5568), (12, 136, 7488), (12, 138, 7488),
              (14, 152, 5952), (14, 156, 5952))
_HASHES = {
    'native_profiles.h': 'bd4df01669a34049e8f685fadbb679ba6def4f665e25c86cd3778c1027b16fb8',
    'high_rate_profile.h': 'c2a7ab128edd9abcaacfd325c5e9ab3e669f292d046194406b8eac05d4933c91',
}
_NATIVE = b'    {8, 1, 72, 3488},\n'
_HIGH = b'    return channels==1 && ('
_SPI = b'(ticks==72 || ticks==170'
_COPY = b'            memcpy(packet,sample_ready[read_frame]->bytes,BLOCK_BYTES);'
_NEW_COPY = b'            scope_frame_copy::copy(packet,sample_ready[read_frame]->bytes);'


def _once(data, old, new):
    if data.count(old) != 1:
        raise ValueError('Baseline drift or already staged')
    return data.replace(old, new, 1)


def profiles(sketch_files, relay_files):
    """Stage paired headers only, returning new basename-to-bytes maps."""
    try:
        for name, digest in _HASHES.items():
            value = sketch_files[name]
            if not isinstance(value, bytes) or value != relay_files[name] or hashlib.sha256(value).hexdigest() != digest:
                raise ValueError('Paired profile baseline differs or has drifted')
        native = sketch_files['native_profiles.h']
        high = sketch_files['high_rate_profile.h']
    except KeyError as exc:
        raise ValueError('Missing paired profile header') from exc
    rows = b''.join(f'    {{{bits}, 1, {ticks}, {pairs}}},\n'.encode() for bits, ticks, pairs in CANDIDATES)
    terms = b''.join(f'(bits=={bits} && ticks=={ticks} && pairs=={pairs}) || '.encode() for bits, ticks, pairs in CANDIDATES)
    native = _once(native, _NATIVE, rows + _NATIVE)
    high = _once(high, _HIGH, _HIGH + terms)
    high = _once(high, _SPI, b'(ticks==66 || ticks==67 || ticks==72 || ticks==170')
    sketch, relay = dict(sketch_files), dict(relay_files)
    for files in (sketch, relay):
        files['native_profiles.h'] = native
        files['high_rate_profile.h'] = high
    return sketch, relay


def candidate(sketch_bytes_map, relay_bytes_map):
    """Stage all known candidates and the pipelined copy in copied maps."""
    sketch, relay = profiles(sketch_bytes_map, relay_bytes_map)
    try:
        source = sketch['sketch.ino']
        if not isinstance(source, bytes) or source.count(b'#include "frame_copy.h"') != 1 or source.count(b'static_assert(BLOCK_BYTES==scope_frame_copy::bytes);') != 1:
            raise ValueError('Frame-copy baseline drift')
        sketch['sketch.ino'] = _once(source, _COPY, _NEW_COPY)
    except KeyError as exc:
        raise ValueError('Missing sketch') from exc
    return sketch, relay

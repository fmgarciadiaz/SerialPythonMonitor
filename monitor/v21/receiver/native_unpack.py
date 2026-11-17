"""Vectorized native payload unpacking; wire validation stays in the decoder."""
from functools import lru_cache

try:
    import numpy as np
except ImportError:
    np = None  # Keep stdlib diagnostic readers usable without NumPy.


class NativeRecords:
    """Array-backed sample sequence; Python rows are materialized on demand."""
    def __init__(self, array):
        self.array = array
    def __len__(self):
        return len(self.array)
    def __getitem__(self, index):
        if isinstance(index, slice):
            return NativeRecords(self.array[index])
        return tuple(int(value) for value in self.array[index])
    def __iter__(self):
        return (tuple(int(value) for value in row) for row in self.array)


def numeric_records(rows):
    if np is None or isinstance(rows, NativeRecords):
        return rows
    return NativeRecords(np.asarray(rows, dtype=np.uint32).reshape(-1, 4))


def join_records(blocks):
    if not blocks:
        return []
    if len(blocks) == 1:
        return blocks[0]
    return NativeRecords(np.concatenate([block.array for block in blocks]))


@lru_cache(maxsize=32)
def _offsets(count):
    offsets = np.arange(count, dtype=np.uint32)
    offsets.flags.writeable = False
    return offsets


def unpack_native(payload, bits, channels, count, timestamp, period, index, numeric=False):
    if np is None:
        return None
    if bits in (8, 16):
        values = np.frombuffer(payload, dtype='u1' if bits == 8 else '<u2')
    else:
        group = 4 if bits in (10, 14) else 2
        width = group * bits // 8
        octets = np.frombuffer(payload, dtype=np.uint8).reshape(-1, width)
        if bits == 12:
            decoded = np.empty((len(octets), 2), dtype=np.uint16)
            decoded[:,0] = octets[:,0].astype(np.uint16) | ((octets[:,1].astype(np.uint16) & 15) << 8)
            decoded[:,1] = (octets[:,1].astype(np.uint16) >> 4) | (octets[:,2].astype(np.uint16) << 4)
            values = decoded.reshape(-1)
        else:
            words = np.zeros(len(octets), dtype=np.uint64)
            for byte in range(width):
                words |= octets[:, byte].astype(np.uint64) << (8 * byte)
            shifts = np.arange(group, dtype=np.uint64) * bits
            values = ((words[:, None] >> shifts) & ((1 << bits) - 1)).reshape(-1)
    values = values.reshape(count, channels)
    if bits not in (8,12) or (bits==8 and not numeric):
        # Preserve the established path where benchmarks showed no improvement.
        offsets=np.arange(count,dtype=np.uint64)
        timestamps=(timestamp+offsets*period)&0xffffffff
        indices=(index+offsets)&0xffffffff
        if numeric:
            records=np.empty((count,4),dtype=np.uint32)
            records[:,0]=timestamps;records[:,1]=values[:,0]
            records[:,2]=values[:,1] if channels==2 else 0
            records[:,3]=indices
            return NativeRecords(records)
        return list(zip(timestamps.tolist(),values[:,0].tolist(),
                        values[:,1].tolist() if channels==2 else [0]*count,indices.tolist()))
    offsets = _offsets(count)
    # Uint32 ufunc operations wrap modulo 2**32, matching the wire fields.
    timestamp32 = np.uint32(timestamp & 0xffffffff)
    period32 = np.uint32(period & 0xffffffff)
    index32 = np.uint32(index & 0xffffffff)
    if numeric:
        # Wire timestamps/indices are uint32 and ADC values are at most uint16.
        # Keep their exact width through transport; scale only voltage columns.
        records = np.empty((count,4), dtype=np.uint32)
        np.multiply(offsets, period32, out=records[:,0])
        np.add(records[:,0], timestamp32, out=records[:,0])
        records[:,1] = values[:,0]
        records[:,2] = values[:,1] if channels == 2 else 0
        np.add(offsets, index32, out=records[:,3])
        return NativeRecords(records)
    timestamps = (offsets * period32 + timestamp32).tolist()
    indices = (offsets + index32).tolist()
    a = values[:, 0].tolist()
    b = values[:, 1].tolist() if channels == 2 else [0] * count
    return list(zip(timestamps, a, b, indices))

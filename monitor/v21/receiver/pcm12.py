"""Lossless 12-bit DAC packing for the paired V21 640-sample audio transport."""
import numpy as np

MAX_POINTS = 640


def pack(codes):
    values = np.asarray(codes)
    if values.ndim != 1 or values.dtype.kind not in 'ui' or not 1 <= len(values) <= MAX_POINTS:
        raise ValueError('Expected 1 to 640 unsigned 12-bit samples')
    if np.any(values > 4095) or np.any(values < 0):
        raise ValueError('PCM sample exceeds DAC range')
    values = values.astype(np.uint16, copy=False)
    pairs = len(values) // 2
    data = bytearray((len(values) * 12 + 7) // 8)
    for i in range(pairs):
        a, b = int(values[2*i]), int(values[2*i+1])
        data[3*i:3*i+3] = bytes((a & 255, (a >> 8) | ((b & 15) << 4), b >> 4))
    if len(values) % 2:
        a = int(values[-1])
        data[-2:] = bytes((a & 255, a >> 8))
    return bytes(data)


def unpack(data, count):
    if type(count) is not int or not 1 <= count <= MAX_POINTS or len(data) != (count * 12 + 7) // 8:
        raise ValueError('Invalid PCM12 length')
    if count % 2 and data[-1] & 240:
        raise ValueError('Nonzero PCM12 padding')
    values = np.empty(count, dtype=np.uint16)
    for i in range(count // 2):
        a, middle, b = data[3*i:3*i+3]
        values[2*i] = a | ((middle & 15) << 8)
        values[2*i+1] = (middle >> 4) | (b << 4)
    if count % 2:
        values[-1] = data[-2] | (data[-1] << 8)
    return values

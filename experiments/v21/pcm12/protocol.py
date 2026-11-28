"""Private PCM12 frame encoder. Requires the paired PCM12 firmware and relay."""
import struct
from monitor.v21.receiver.unoq_wav import _frame, _finish
from experiments.v21.pcm12.codec import pack


def chunk(request_id, session, offset, codes):
    data = pack(codes)
    packet = _frame(13, request_id)
    struct.pack_into('<IIHBB', packet, 16, session, offset, len(codes), 1, 0)
    packet[28:28+len(data)] = data
    return _finish(packet)

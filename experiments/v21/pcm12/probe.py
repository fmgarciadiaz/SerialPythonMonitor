"""Board-local, single-client PCM probe. Run under the Q owner's lease."""
import json
import math
import socket
import struct
import sys
import time
import zlib


def probe(config, seconds, result):
    counter = 0x80001000
    audio_rate, block = 40000, 640
    total = seconds * audio_rate
    # Each block contains exactly 12 cycles at 1 kHz.
    values=[round(2048+160*math.sin(2*math.pi*i/40)) for i in range(block)]
    tone=bytes(v for a,b in zip(values[::2],values[1::2]) for v in (a&255,(a>>8)|((b&15)<<4),b>>4))
    with socket.create_connection(('127.0.0.1', 8766), timeout=2) as conn:
        with conn.makefile('rb') as stream:
            def receive():
                frame = stream.read(992)
                if len(frame) != 992:
                    raise RuntimeError('Relay closed the flow')
                if frame[:4] != b'SCP1' or zlib.crc32(frame[:988]) != struct.unpack_from('<I', frame, 988)[0]:
                    raise RuntimeError('Invalid SCP1 frame')
                kind = struct.unpack_from('<H', frame, 6)[0]
                if kind == 20 and struct.unpack_from('<I', frame, 48)[0] == 2388059:
                    dropped, fatal = struct.unpack_from('<II', frame, 56)
                    peak = struct.unpack_from('<I', frame, 92)[0]
                    result['peak'] = max(result['peak'], peak)
                    if dropped or fatal:
                        raise RuntimeError(f'ADC dropped={dropped} fatal={fatal}')
                return kind, frame

            def send(kind, payload):
                nonlocal counter
                counter += 1
                frame = (struct.pack('<4sHHII', b'SCP1', 4, kind, counter, 972) + payload).ljust(988, b'\0')
                conn.sendall(frame + struct.pack('<I', zlib.crc32(frame)))
                while True:
                    response_kind, reply = receive()
                    if response_kind == 12 and struct.unpack_from('<I', reply, 16)[0] == counter:
                        _, session, state, reason, free, accepted, played = struct.unpack_from('<IIBBHII', reply, 16)
                        result.update(accepted=accepted, played=played, state=state)
                        if reason or state in (4, 5):
                            raise RuntimeError(f'DAC state={state} reason={reason}')
                        return session, free

            def command(session, op, count=0):
                return send(11, struct.pack('<IB3xII', session, op, count, audio_rate if op == 1 else 0))

            conn.sendall(config)
            while True:
                kind, frame = receive()
                if kind == 20 and struct.unpack_from('<I', frame, 48)[0] == 2388059:
                    break
            session, capacity = command(0x80001001, 1, total)
            try:
                offset = 0
                for _ in range(min(capacity, 30)):
                    if offset >= total:
                        break
                    send(13, struct.pack('<IIHH', session, offset, block, 1) + tone)
                    offset += block
                    end = time.monotonic() + .008
                    while time.monotonic() < end:
                        receive()
                _, free = command(session, 2)
                deadline = time.monotonic() + seconds + 2
                next_fill = time.monotonic()
                while result['played'] < total and time.monotonic() < deadline:
                    if time.monotonic() < next_fill:
                        receive()
                        continue
                    if offset < total and free:
                        _, free = send(13, struct.pack('<IIHH', session, offset, block, 1) + tone)
                        offset += block
                        next_fill += .016
                    else:
                        _, free = command(session, 0)
                        next_fill = time.monotonic() + .040
                result['complete'] = result['played'] == total
            finally:
                if result.get('complete'):
                    command(session, 3)


if __name__ == '__main__':
    result = dict(peak=0, complete=False)
    try:
        probe(bytes.fromhex(sys.argv[1]), int(sys.argv[2]), result)
    except (OSError, RuntimeError) as exc:
        result['error'] = str(exc)
    print(json.dumps(result))

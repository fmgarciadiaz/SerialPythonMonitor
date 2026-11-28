"""Board-local, single-client PCM probe. Run under the Q owner's lease."""
import json
import math
import socket
import struct
import sys
import time
import zlib


def probe(config, seconds, result, audio_rate=40000, strict_pacing=False):
    counter = 0x80001000
    block = 480
    result['audio_rate'] = audio_rate
    result['strict_pacing'] = strict_pacing
    result['phase'] = 'acquisition'
    total = seconds * audio_rate
    # Integral 1 kHz cycles at either supported output rate.
    tone = struct.pack('<480H', *(round(2048 + 160 * math.sin(2 * math.pi * i * 1000 / audio_rate))
                                for i in range(block)))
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
            result['phase']='priming'
            session, capacity = command(0x80001001, 1, total)
            try:
                offset = 0
                for _ in range(min(capacity, 30)):
                    if offset >= total:
                        break
                    send(13, struct.pack('<IIHH', session, offset, block, 0) + tone)
                    offset += block
                    end = time.monotonic() + block / (audio_rate if strict_pacing else 2 * audio_rate)
                    while time.monotonic() < end:
                        receive()
                result['phase']='requesting_play'
                _, free = command(session, 2)
                result['play_confirmed']=True
                result['phase']='playing'
                deadline = time.monotonic() + seconds + 2
                next_fill = time.monotonic()
                while result['played'] < total and time.monotonic() < deadline:
                    if time.monotonic() < next_fill:
                        receive()
                        continue
                    if offset < total and free:
                        sent_at = time.monotonic()
                        _, free = send(13, struct.pack('<IIHH', session, offset, block, 0) + tone)
                        offset += block
                        if strict_pacing:
                            next_fill = sent_at + block / audio_rate
                        else:
                            next_fill += block / audio_rate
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

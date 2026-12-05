"""Build one isolated relay policy with the installed firmware unchanged."""
import argparse
import hashlib
import json
from pathlib import Path
import tempfile

from monitor.v21.q_support.board import Board
from monitor.v21.q_support.board_owner import board_owner
from monitor.v21.q_support.recovery import RecoveryBackend


def candidate(source, variant):
    if variant == 'batch-adc8':
        old = '(profile->ticks==67 || profile->ticks==66 || profile->ticks==65 || profile->ticks==64) && profile->node_pairs==3488'
        new = '(profile->ticks==80 || profile->ticks==72 || profile->ticks==67 || profile->ticks==66 || profile->ticks==65 || profile->ticks==64) && profile->node_pairs==3488'
    elif variant == 'accept-multibit':
        old = '''client>=0 && !checker.mode && checker.bits==8 &&
            (checker.period==((3488U<<16)|67U) || checker.period==((3488U<<16)|66U) || checker.period==((3488U<<16)|65U) || checker.period==((3488U<<16)|64U))'''
        new = '''client>=0 && !checker.mode && profile &&
            ((checker.bits==8 &&
              (checker.period==((3488U<<16)|67U) || checker.period==((3488U<<16)|66U) || checker.period==((3488U<<16)|65U) || checker.period==((3488U<<16)|64U))) ||
             (checker.bits!=8 && scope_queue_capacity(profile->bits,profile->channels,profile->ticks,profile->node_pairs)==16U))'''
    else:
        raise ValueError(f'Unknown variant: {variant}')
    if source.count(old) != 1:
        raise ValueError('Expected relay policy anchor changed')
    return source.replace(old, new, 1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('variant', choices=('batch-adc8', 'accept-multibit'))
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    out = args.output
    out.mkdir()
    root = Path('arduino/v21')
    board = Board(json.loads((root / 'unoq.json').read_text()))
    backend = RecoveryBackend(board.serial)
    edited = candidate((root / 'relay/unoq_config_stream.c').read_text(), args.variant)
    with board_owner(board.serial, 'Compilar política privada del relay'), tempfile.TemporaryDirectory() as tmp:
        baseline = backend.preflight()
        remote = board.shell('mktemp', '-d', '/tmp/v21-relay-policy.XXXXXXXX', capture=True).stdout.strip()
        try:
            for source in sorted((root / 'relay').iterdir()):
                if not source.is_file():
                    continue
                local = Path(tmp) / source.name
                local.write_bytes(edited.encode() if source.name == 'unoq_config_stream.c' else source.read_bytes())
                board.run('push', str(local), remote + '/' + source.name, capture=True)
            uid = board.shell('id', '-u', capture=True).stdout.strip()
            gid = board.shell('id', '-g', capture=True).stdout.strip()
            board.shell('docker', 'run', '--rm', '--network', 'none', '--user', f'{uid}:{gid}',
                        '-v', remote + ':/build', 'q-gcc', 'cc', '-O2', '-std=c11',
                        '-Wall', '-Wextra', '/build/unoq_config_stream.c', '-lm', '-o', '/build/relay.bin')
            board.run('pull', remote + '/relay.bin', str(out / 'relay.bin'), capture=True)
            board.run('pull', baseline['firmware'], str(out / 'sketch.ino.bin'), capture=True)
        finally:
            board.shell('rm', '-r', '--', remote)
        if backend.preflight()['identity'] != baseline['identity']:
            raise RuntimeError('La pareja instalada cambió durante la compilación')
    def sha(path):
        return hashlib.sha256(path.read_bytes()).hexdigest()
    firmware_hash = sha(out / 'sketch.ino.bin')
    if firmware_hash != baseline['identity']['firmware_sha256']:
        raise RuntimeError('Firmware de referencia distinto')
    sketch = out / 'candidate_sources' / 'sketch.ino'
    sketch.parent.mkdir()
    sketch.write_bytes((board.local / 'sketch/sketch.ino').read_bytes())
    (out / 'relay_source.c').write_text(edited)
    (out / 'build.json').write_text(json.dumps(dict(
        baseline=baseline['identity'], variant=args.variant, relay_only=True,
        firmware_sha256=firmware_hash, relay_sha256=sha(out / 'relay.bin'),
        sources={sketch.name: sha(sketch)}, performance_acceptance_eligible=True,
        counter_semantics='installed firmware timing',), indent=2) + '\n')


if __name__ == '__main__':
    main()

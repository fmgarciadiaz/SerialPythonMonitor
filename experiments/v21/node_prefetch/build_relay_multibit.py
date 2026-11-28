"""Build a relay-only batch candidate for three exact, tested CH1 profiles."""
import hashlib
import json
from pathlib import Path
import tempfile
from monitor.v21.q_support.board_owner import board_owner
from monitor.v21.q_support.board import Board
from monitor.v21.q_support.recovery import RecoveryBackend

out = Path('/private/tmp/v21_relay_multibit_20261123')
out.mkdir(exist_ok=False)
board = Board(json.loads(Path('arduino/v21/unoq.json').read_text()))
relay = Path('arduino/v21/relay')
src = (relay/'unoq_config_stream.c').read_text()
old = 'profile->bits==8 && profile->channels==1 &&\n            (profile->ticks==67 || profile->ticks==66) && profile->node_pairs==3488'
new = '''profile->channels==1 && ((profile->bits==8 &&
            (profile->ticks==67 || profile->ticks==66) && profile->node_pairs==3488) ||
            (profile->bits==10 && profile->ticks==118 && profile->node_pairs==5568) ||
            (profile->bits==12 && profile->ticks==145 && profile->node_pairs==7488) ||
            (profile->bits==14 && profile->ticks==160 && profile->node_pairs==5952))'''
if src.count(old)!=1: raise ValueError('Unexpected relay source')
with board_owner(board.serial,'Build private multibit relay'):
    backend=RecoveryBackend(board.serial);identity=backend.preflight()['identity']
    remote=board.shell('mktemp','-d','/tmp/v21-multibit.XXXXXXXX',capture=True).stdout.strip()
    try:
        with tempfile.TemporaryDirectory() as tmp:
            for p in relay.iterdir():
                if not p.is_file(): continue
                target=Path(tmp)/p.name
                target.write_bytes(src.replace(old,new).encode() if p.name=='unoq_config_stream.c' else p.read_bytes())
                board.run('push',str(target),remote+'/'+p.name,capture=True)
        uid=board.shell('id','-u',capture=True).stdout.strip();gid=board.shell('id','-g',capture=True).stdout.strip()
        board.shell('docker','run','--rm','--network','none','--user',uid+':'+gid,'-v',remote+':/build',
                    'q-gcc','cc','-O2','-std=c11','-Wall','-Wextra','/build/unoq_config_stream.c','-lm','-o','/build/relay.bin')
        board.run('pull',remote+'/relay.bin',str(out/'relay.bin'),capture=True)
        board.run('pull','/home/arduino/ArduinoApps/scope-v21/.cache/sketch/sketch.ino.bin',str(out/'sketch.ino.bin'),capture=True)
    finally: board.shell('rm','-rf',remote)
    if backend.preflight()['identity']!=identity: raise RuntimeError('Installed pair changed')
    sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
    if sha(out/'sketch.ino.bin')!=identity['firmware_sha256']:raise RuntimeError('Firmware differs')
    sources=out/'candidate_sources';sources.mkdir()
    (sources/'sketch.ino').write_bytes((board.local/'sketch/sketch.ino').read_bytes())
    (out/'relay_source.c').write_text(src.replace(old,new))
    (out/'build.json').write_text(json.dumps(dict(baseline=identity,relay_only=True,relay_sha256=sha(out/'relay.bin'),
        firmware_sha256=sha(out/'sketch.ino.bin'),performance_acceptance_eligible=True,
        counter_semantics='legacy take-to-release',sources={'sketch.ino':sha(sources/'sketch.ino')}),indent=2)+'\n')
print('Private relay built')

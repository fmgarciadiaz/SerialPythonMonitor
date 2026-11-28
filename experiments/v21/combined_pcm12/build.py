import json,tempfile,shutil
from pathlib import Path
from monitor.v21.q_support.board_owner import board_owner
from monitor.v21.q_support.board import Board
from monitor.v21.q_support.recovery import RecoveryBackend
from experiments.v21.combined_pcm12.stage import candidate
import argparse
parser=argparse.ArgumentParser()
parser.add_argument('--index',action='store_true',help='Private constant-time DAC slot lookup')
options=parser.parse_args()
if options.index:
 from experiments.v21.combined_pcm12_index.stage import candidate
b=Board(json.loads(Path('arduino/v21/unoq.json').read_text()))
with board_owner(b.serial,'Compile private combined PCM12 pair'),tempfile.TemporaryDirectory() as tmp:
 backend=RecoveryBackend(b.serial);before=backend.preflight()
 source=Path(tmp)/'app';shutil.copytree(b.local,source,ignore=shutil.ignore_patterns('.cache','__pycache__','*.pyc'))
 sketch={p.name:p.read_bytes() for p in (source/'sketch').iterdir() if p.is_file()}
 relay={p.name:p.read_bytes() for p in Path('arduino/v21/relay').iterdir() if p.is_file()}
 changed,relay=candidate(sketch,relay)
 for name,data in changed.items():(source/'sketch'/name).write_bytes(data)
 out=Path('/private/tmp/v21_combined_pcm12_index_build' if options.index else '/private/tmp/v21_combined_pcm12_build');out.mkdir(exist_ok=True)
 old=b.local;b.local=source
 try:b.compile(out)
 finally:b.local=old
 remote=b.shell('mktemp','-d','/tmp/v21-relay-build.XXXXXXXX',capture=True).stdout.strip()
 try:
  for name,data in relay.items():
   p=Path(tmp)/name;p.write_bytes(data);b.run('push',str(p),remote+'/'+name,capture=True)
  b.shell('docker','run','--rm','--user','0:0','-v',remote+':/build','q-gcc','cc','-O2','-std=c11','-Wall','-Wextra','/build/unoq_config_stream.c','-lm','-o','/build/relay.bin')
  b.run('pull',remote+'/relay.bin',str(out/'relay.bin'),capture=True)
 finally:b.shell('rm','-rf',remote)
 assert backend.preflight()['identity']==before['identity']
 print('PCM12 combined pair built; installed pair unchanged',flush=True)

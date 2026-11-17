"""ARM64 CPU microbenchmark; no GPIO, SPI or deployment. Explicit CLI only."""
import sys,json,hashlib,re,tempfile,zipfile,uuid
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT))
from experiments.v20.relay_word_ping.stage import candidate
from monitor.v20.board_owner import board_owner
from monitor.v20.q_support.board import Board,source_files
from monitor.v20.io.live_connection import installed_identity
from monitor.v20.q_support.recovery import pending_path
from monitor.v20.q_support.prepare import atomic_report

def main():
 import argparse
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--serial',required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
 out=a.output.resolve()
 if out.exists() or not out.is_relative_to(ROOT/'diagnosticos/resultados_v20'):p.error('New V20 directory required')
 out.mkdir(parents=True);report=dict(ok=False,physical_acceptance=False);save=lambda:atomic_report(out/'report.json',report)
 board=Board(json.loads((ROOT/'arduino/v20/unoq.json').read_text()));board.serial=a.serial
 stage='/tmp/arduscopio-ping-bench-'+uuid.uuid4().hex;complete=False
 try:
  with board_owner(a.serial,'ARM64 PING CPU benchmark; no acquisition validation'):
   if pending_path(a.serial).exists():raise RuntimeError('Pending recovery')
   report['identity_before']=installed_identity(a.serial)
   if 'ESTAB' in board.shell('ss','-tn','sport','=',':8766',capture=True).stdout:raise RuntimeError('Active acquisition')
   folder=ROOT/'arduino/v20/relay';files={f.relative_to(folder).as_posix():f.read_bytes() for f in source_files(folder)}
   changed=candidate(files)['base_verifier.c'].decode();function=re.search(r'static void ping\(.*?\n}\n',changed,re.S).group().replace('static void ping(','static void word_ping(',1)
   code=Path(__file__).with_name('bench.c').read_text().replace('/* FAST_GENERATOR */',function)
   report['source_sha256']=hashlib.sha256(code.encode()).hexdigest();report['stage']=stage;save()
   with tempfile.TemporaryDirectory() as d:
    archive=Path(d)/'source.zip'
    with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED) as z:
     for name,data in files.items():z.writestr('relay/'+name,data)
     z.writestr('bench.c',code)
    board.shell('mkdir',stage);board.run('push',str(archive),stage+'/source.zip',capture=True)
   board.shell('python3','-c','import zipfile,sys;zipfile.ZipFile(sys.argv[1]+"/source.zip").extractall(sys.argv[1])',stage)
   uid=board.shell('id','-u',capture=True).stdout.strip();gid=board.shell('id','-g',capture=True).stdout.strip()
   common=['docker','run','--rm','--network','none','--cap-drop','ALL','--security-opt','no-new-privileges','--user',uid+':'+gid,'-v',stage+':/build','q-gcc']
   result=board.shell(*common,'cc','-O2','-std=c11','-Wall','-Wextra','-Werror','-I/build/relay','/build/bench.c','-lm','-o','/build/bench',capture=True)
   report['compile_returncode']=result.returncode
   if result.returncode:raise RuntimeError(result.stderr[-3000:])
   result=board.shell(*common,'/build/bench',capture=True)
   complete=True
   if result.returncode:raise RuntimeError(result.stderr[-2000:])
   report['benchmark']=json.loads(result.stdout);report['identity_after']=installed_identity(a.serial)
   report['ok']=report['identity_before']==report['identity_after']
   board.shell('rm','-rf',stage);report['stage_removed']=True
 except Exception as exc:report['error']=repr(exc)
 save();print(json.dumps(report));return 0 if report['ok'] else 1
if __name__=='__main__':raise SystemExit(main())

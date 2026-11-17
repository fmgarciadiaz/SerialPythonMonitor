"""Build an isolated ARM64 relay candidate; never replace/restart the installed pair."""
import argparse,hashlib,json,shlex,subprocess,sys,uuid
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from monitor.v20.board_owner import board_owner
from monitor.v20.io.live_connection import installed_identity
from monitor.v20.q_support.board import Board,source_files
from monitor.v20.q_support.prepare import atomic_report

def digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--serial',required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();output=args.output.resolve()
    if output.exists() or not output.is_relative_to(ROOT/'diagnosticos/resultados_v20'):
        parser.error('Choose a new directory under diagnosticos/resultados_v20')
    output.mkdir(parents=True)
    board=Board(json.loads((ROOT/'arduino/v20/unoq.json').read_text()));board.serial=args.serial
    token=uuid.uuid4().hex;stage='/home/arduino/.cache/serialmonitor/v20-tcp-partial-'+token
    report=dict(ok=False,private=True,promoted=False,deploys=False,stage=stage,sources={})
    save=lambda:atomic_report(output/'report.json',report)
    with board_owner(args.serial,'build isolated TCP relay; no deployment'):
        try:
            baseline=installed_identity(args.serial);report['identity_before']=baseline
            if 'ESTAB' in board.shell('ss','-tn','sport','=',':8766',capture=True).stdout:
                raise RuntimeError('TCP reader active; do not compile during validation')
            source=ROOT/'arduino/v20/relay';candidate=ROOT/'experiments/v20/tcp_partial_fastpath'
            header=candidate/'frame_send_queue.h'
            text=(source/'unoq_config_stream.c').read_text();anchor='if(cpu || send_queue.count)'
            if text.count(anchor)!=1:raise RuntimeError('Relay fastpath anchor changed')
            private_c=output/'unoq_config_stream.c';private_c.write_text(text.replace(anchor,'if(true)'))
            report['compiler_image']=json.loads(board.shell('docker','image','inspect','q-gcc',capture=True).stdout)[0]['Id']
            uid=board.shell('id','-u',capture=True).stdout.strip()
            gid=board.shell('id','-g',capture=True).stdout.strip()
            if not uid.isdigit() or not gid.isdigit():raise RuntimeError('Invalid compiler ownership')
            report['compiler_user']=uid+':'+gid
            board.shell('mkdir','-p',stage)
            for path in source_files(source):
                selected=header if path.name=='frame_send_queue.h' else private_c if path.name=='unoq_config_stream.c' else path
                relative=path.relative_to(source).as_posix()
                if '/' in relative:raise RuntimeError('Audit nested relay source before staging')
                report['sources'][relative]=digest(selected)
                board.run('push',str(selected),stage+'/'+relative,capture=True)
            report['header_sha256']=digest(header);save()
            command=['docker','run','--rm','--name','v20-tcp-build-'+token,'--network','none',
                     '--user',report['compiler_user'],'--cap-drop','ALL','--security-opt','no-new-privileges',
                     '-v',stage+':/build','q-gcc','cc','-O2','-std=c11','-Wall','-Wextra','-Werror',
                     '/build/unoq_config_stream.c','-lm','-o','/build/relay.bin']
            report['compile_command']=command;save()
            with (output/'compile.log').open('w') as log:
                subprocess.run([board.adb,'-s',args.serial,'shell',shlex.join(command)],stdout=log,stderr=subprocess.STDOUT,check=True,timeout=300)
            board.run('pull',stage+'/relay.bin',str(output/'relay.bin'),capture=True)
            remote=board.shell('sha256sum',stage+'/relay.bin',capture=True).stdout.split()[0]
            if digest(output/'relay.bin')!=remote:raise RuntimeError('Candidate transfer hash mismatch')
            report['candidate_relay_sha256']=remote
            report['identity_after']=installed_identity(args.serial)
            if report['identity_after']!=baseline:raise RuntimeError('Installed pair changed during build')
            report['ok']=True
        except Exception as exc:report['error']=f'{type(exc).__name__}: {exc}'
        finally:save()
    print(json.dumps({k:report.get(k) for k in ('ok','error','candidate_relay_sha256','deploys')}))
    return 0 if report['ok'] else 1

if __name__=='__main__':raise SystemExit(main())

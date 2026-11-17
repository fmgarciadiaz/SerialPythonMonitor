"""Compile a private WAV current-index candidate; never deploy, stop or reset Q.

The detached supervisor survives a lost USB client. An uncertain stage is retained
for inspection; never delete it or interrupt its compiler while status is running.
"""
import argparse
import hashlib
import json
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile
import time
import uuid
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from monitor.v20.board_owner import board_owner
from monitor.v20.io.live_connection import installed_identity
from monitor.v20.q_support.board import Board, source_files
from monitor.v20.q_support.prepare import atomic_report
from monitor.v20.q_support.working_pair import RECEIPT, checked_local, working_identity

OLD = '''SCOPE_WAV_FAST static int current() {
    const uint32_t address=GPDMA1_Channel4->CSAR;
    const uint32_t remaining=GPDMA1_Channel4->CBR1 & DMA_CBR1_BNDT;
    if(address==reinterpret_cast<uint32_t>(&neutral)) return -2;
    for(unsigned i=0;i<scope_wav::SLOTS;++i) {
        const uint32_t begin=reinterpret_cast<uint32_t>(data+i*scope_wav::POINTS);
        if(address>=begin && address<begin+scope_wav::POINTS*sizeof(uint16_t) &&
           remaining<=scope_wav::POINTS*sizeof(uint16_t) && (address-begin)%sizeof(uint16_t)==0 &&
           address-begin+remaining==nodes[i].LinkRegisters[2]) return int(i);
    }
    return -1;
}'''
NEW = '''SCOPE_WAV_FAST static int current() {
    static_assert(scope_wav::SLOTS == wav_current_candidate::slots);
    static_assert(scope_wav::POINTS == wav_current_candidate::points);
    const uint32_t address=GPDMA1_Channel4->CSAR;
    const uint32_t remaining=GPDMA1_Channel4->CBR1 & DMA_CBR1_BNDT;
    return wav_current_candidate::current(
        address, remaining, reinterpret_cast<uint32_t>(data),
        reinterpret_cast<uint32_t>(&neutral),
        [](unsigned slot) -> uint32_t { return nodes[slot].LinkRegisters[2]; });
}'''


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def candidate_sources(receipt, serial, variant='current-index'):
    """Pure local preparation: unchanged baseline plus exactly one header/body edit."""
    checked_local(receipt, serial)
    source = ROOT / 'arduino/v20/oscilloscope/sketch'
    files = {p.relative_to(source).as_posix(): p.read_bytes() for p in source_files(source)}
    if variant=='chunk-profile':
        from experiments.v20.wav_chunk_profile.stage import instrument
        return instrument(files)
    if variant=='chunk-copy':
        from experiments.v20.wav_chunk_copy.stage import candidate
        return candidate(files)
    if variant=='ping-words':
        from experiments.v20.ping_words.stage import candidate
        return candidate(files)
    if variant=='prepare-profile':
        from experiments.v20.prepare_profile.stage import instrument
        return instrument(files)
    if variant=='frame-copy':
        from experiments.v20.frame_copy.stage import candidate
        return candidate(files)
    if variant in ('higher-rates', 'higher-rates15','higher-rates-poll250','higher-rates-pack8','higher-rates-rearm','higher-rates-fault','higher-rates-2500','higher-rates-2500-detail'):
        if variant=='higher-rates-2500-detail':
            from experiments.v20.adc8_fault_diagnostic.stage import candidate_2500_detail as candidate
        elif variant=='higher-rates-2500':
            from experiments.v20.adc8_fault_diagnostic.stage import candidate_2500 as candidate
        elif variant=='higher-rates-fault':
            from experiments.v20.adc8_fault_diagnostic.stage import candidate
        elif variant=='higher-rates-rearm':
            from experiments.v20.spi_rearm.stage import candidate
        elif variant=='higher-rates-pack8':
            from experiments.v20.packed8_queue.stage import candidate
        elif variant=='higher-rates-poll250':
            from experiments.v20.adc8_poll250.stage import candidate
        elif variant == 'higher-rates':
            from experiments.v20.higher_rates.profile import candidate
        else:
            from experiments.v20.higher_rates15.profile import candidate
        relay={p.relative_to(ROOT/'arduino/v20/relay').as_posix():p.read_bytes()
               for p in source_files(ROOT/'arduino/v20/relay')}
        sketch,_=candidate(files,relay)
        return sketch
    if variant=='rate-22':
        from experiments.v20.frame_copy.stage import candidate as frame_candidate
        from experiments.v20.adc8_22_profile.profile import candidate as rate_candidate
        relay={p.name:p.read_text() for p in source_files(ROOT/'arduino/v20/relay')}
        sketch,_=rate_candidate({n:b.decode() for n,b in files.items()},relay,ticks=72)
        from experiments.v20.adc8_pack.stage import candidate as pack_candidate
        return pack_candidate(frame_candidate({n:t.encode() for n,t in sketch.items()}))
    if variant!='current-index':raise ValueError('Unknown private variant')
    text = files['wav_dma.h'].decode()
    if text.count(OLD) != 1 or text.count('#include "wav_storage.h"') != 1:
        raise RuntimeError('Exact unique WAV current/include anchor changed')
    if 'current_index.h' in files:
        raise RuntimeError('Candidate header already exists in baseline')
    files['wav_dma.h'] = text.replace(OLD, NEW).replace(
        '#include "wav_storage.h"', '#include "wav_storage.h"\n#include "current_index.h"').encode()
    files['current_index.h'] = (ROOT / 'experiments/v20/wav_current_index/current_index.h').read_bytes()
    return files


# No upload, app management, GPIO, network reader or large artifact copies here.
SUPERVISOR = r'''import hashlib,json,os,pathlib,shutil,subprocess,sys
root=pathlib.Path(sys.argv[1]); fqbn=sys.argv[2];expected=sys.argv[3]
artifacts={}; control=None; code=None

def status(state,**values):
 p=root/'status.tmp';p.write_text(json.dumps(dict(pid=os.getpid(),state=state,control=control,**values)));p.replace(root/'status.json')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def record(name,p):artifacts[name]=dict(sha256=sha(p),bytes=p.stat().st_size)
def compile_one(label):
 global code
 code=None
 command=['nice','-n','19','arduino-cli','compile','--fqbn',fqbn,'--profile','default','--build-path',str(root/'build'),str(root/'sketch')]
 with (root/(label+'.log')).open('wb') as log:
  child=subprocess.Popen(command,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
  status('running',phase=label,compiler_pid=child.pid,command=command)
  written=0; truncated=False
  while True:
   block=child.stdout.read(65536)
   if not block:break
   room=max(0,4*1024*1024-written);log.write(block[:room]);written+=min(room,len(block));truncated|=len(block)>room
  code=child.wait()
 record(label+'.log',root/(label+'.log'))
 return code,truncated
status('running',phase='starting')
try:
 code,truncated=compile_one('control_compile')
 binary=root/'build/sketch.ino.bin'
 control=dict(exit_code=code,log_truncated=truncated)
 if code!=0:raise RuntimeError('Control target compilation failed')
 control.update(sha256=sha(binary),bytes=binary.stat().st_size)
 control['matches_installed']=control['sha256']==expected
 if not control['matches_installed']:raise RuntimeError('Control BIN differs from installed firmware; candidate compile prohibited')
 for source in (root/'candidate').rglob('*'):
  if source.is_file():
   dest=root/'sketch'/source.relative_to(root/'candidate');dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(source,dest)
 code,truncated=compile_one('compile')
 if code==0:
  if not binary.is_file():raise RuntimeError('Successful compiler produced no sketch.ino.bin')
  record('sketch.ino.bin',binary)
 inspection={'available':False,'reason':'ELF or ARM objdump unavailable'}
 elfs=list((root/'build').glob('sketch.ino*.elf'))
 tools=list(pathlib.Path('/home/arduino/.arduino15').glob('**/bin/*objdump'))
 tools=[p for p in tools if 'arm' in p.name]
 if code==0 and elfs and tools:
  objdump=tools[0];elf=next((p for p in elfs if p.name=='sketch.ino.elf'),elfs[0])
  symbols=subprocess.check_output([str(objdump),'-t','-C',str(elf)],text=True)
  names=[line.split()[-1] for line in subprocess.check_output([str(objdump),'-t',str(elf)],text=True).splitlines() if 'current' in line and ('wav' in line or 'current_index' in line)]
  target='\n'.join(line for line in symbols.splitlines() if 'wav_hw::current' in line or 'wav_current_candidate::current' in line)
  with (root/'current_disassembly.txt').open('w') as out:
   out.write('ELF '+elf.name+'\n'+target+'\n')
   for name in names:
    subprocess.run([str(objdump),'-d','--disassemble='+name,str(elf)],stdout=out,check=True)
  record('current_disassembly.txt',root/'current_disassembly.txt')
  inspection=dict(available=bool(names),objdump=str(objdump),elf=elf.name,elf_bytes=elf.stat().st_size,symbols=names,reason=None if names else 'function inlined or absent; no separate symbol')
 status('complete',exit_code=code,artifacts=artifacts,inspection=inspection,compile_log_truncated=truncated)
except BaseException as exc:
 # A compiler is never killed. None means completion cannot be established.
 status('failed',error=type(exc).__name__+': '+str(exc),exit_code=code,artifacts=artifacts)
''' 


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--serial', required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--variant',choices=('current-index','chunk-profile','chunk-copy','ping-words','prepare-profile','frame-copy','rate-22','higher-rates','higher-rates15','higher-rates-poll250','higher-rates-pack8','higher-rates-rearm','higher-rates-fault','higher-rates-2500','higher-rates-2500-detail'),default='current-index')
    args = parser.parse_args()
    output = args.output.resolve()
    if output.exists() or not output.is_relative_to(ROOT / 'diagnosticos/resultados_v20'):
        parser.error('Choose a new directory under diagnosticos/resultados_v20')
    receipt = json.loads(RECEIPT.read_text())
    receipt_sha = digest(RECEIPT)
    files = candidate_sources(receipt, args.serial,args.variant)
    config = json.loads((ROOT / 'arduino/v20/unoq.json').read_text())
    if config['fqbn'] != 'arduino:zephyr:unoq':
        parser.error('Unexpected target FQBN')
    output.mkdir(parents=True)
    stage = '/tmp/arduscopio-wav-index-' + uuid.uuid4().hex
    report = dict(ok=False, private=True, promoted=False, deploys=False, version=20,variant=args.variant,
                  stage=stage, stage_removed=False, receipt_sha256=receipt_sha,
                  tool_sha256=digest(__file__), supervisor_sha256=hashlib.sha256(SUPERVISOR.encode()).hexdigest(),
                  baseline_sources=receipt['v20_sources'],
                  candidate_sources={n: hashlib.sha256(b).hexdigest() for n, b in files.items()})
    save = lambda: atomic_report(output / 'report.json', report)
    save()
    board = Board(config)
    board.serial = args.serial
    runner = lambda *cmd: subprocess.check_output([board.adb, *cmd], text=True)
    completed = False
    pulled = False
    staged = False
    with board_owner(args.serial, 'isolated WAV target compile; no deployment'):
        try:
            baseline = working_identity(args.serial, runner)
            report['identity_before'] = installed_identity(args.serial, runner)
            if report['identity_before'] != baseline:
                raise RuntimeError('Installed identity differs from working baseline')
            if 'ESTAB' in board.shell('ss', '-tn', 'sport', '=', ':8766', capture=True).stdout:
                raise RuntimeError('TCP reader active; compile requires acquisition disconnected')
            with tempfile.TemporaryDirectory(prefix='wav-index-') as temporary:
                archive = Path(temporary) / 'candidate.zip'
                with zipfile.ZipFile(archive, 'w', zipfile.ZIP_DEFLATED) as out:
                    for path in source_files(ROOT / 'arduino/v20/oscilloscope/sketch'):
                        relative = path.relative_to(ROOT / 'arduino/v20/oscilloscope/sketch').as_posix()
                        if digest(path) != receipt['v20_sources']['sketch/' + relative]:
                            raise RuntimeError('Baseline source changed before archive: ' + relative)
                        out.write(path, 'sketch/' + relative)
                    for name,data in files.items():
                        if hashlib.sha256(data).hexdigest()!=receipt['v20_sources'].get('sketch/'+name):
                            out.writestr('candidate/' + name, data)
                    out.writestr('supervisor.py', SUPERVISOR)
                board.shell('mkdir', '-p', stage)
                staged = True
                board.run('push', str(archive), stage + '/candidate.zip', capture=True)
            board.shell('python3', '-c', 'import zipfile,sys; zipfile.ZipFile(sys.argv[1]+"/candidate.zip").extractall(sys.argv[1])', stage)
            # start_new_session plus detached stdio keep compilation independent of ADB.
            launch = ('import subprocess,sys; p=subprocess.Popen(["python3",sys.argv[1]+"/supervisor.py",sys.argv[1],sys.argv[2],sys.argv[3]],'
                      'stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=True);print(p.pid)')
            report['supervisor_pid'] = int(board.shell('python3', '-c', launch, stage, config['fqbn'], baseline['firmware_sha256'], capture=True).stdout.strip())
            save()
            while True:
                raw = board.shell('python3', '-c', 'import pathlib,sys; p=pathlib.Path(sys.argv[1]);print(p.read_text() if p.exists() else "{}")', stage + '/status.json', capture=True).stdout
                status = json.loads(raw)
                report['remote_status'] = status
                save()
                if status.get('state') in ('complete', 'failed'):
                    completed = status.get('exit_code') is not None
                    break
                try:
                    board.shell('python3','-c','import os,sys;os.kill(int(sys.argv[1]),0)',
                                str(report['supervisor_pid']),capture=True)
                except subprocess.CalledProcessError:
                    # The supervisor can publish its terminal status and exit
                    # between our status read and this liveness check.
                    raw=board.shell('python3','-c','import pathlib,sys; p=pathlib.Path(sys.argv[1]);print(p.read_text() if p.exists() else "{}")',
                                    stage+'/status.json',capture=True).stdout
                    status=json.loads(raw);report['remote_status']=status;save()
                    if status.get('state') in ('complete','failed') and status.get('exit_code') is not None:
                        completed=True;break
                    raise
                time.sleep(5)
            if not completed:
                raise RuntimeError('Compiler completion uncertain; retain stage')
            artifacts = status.get('artifacts', {})
            # Always preserve the compile log, including failed compiler output.
            if not artifacts:
                raise RuntimeError('No verified compile log; retain stage')
            for name, metadata in artifacts.items():
                remote = stage + ('/build/' if name == 'sketch.ino.bin' else '/') + name
                board.run('pull', remote, str(output / name), capture=True)
                if digest(output / name) != metadata['sha256']:
                    raise RuntimeError('Artifact transfer SHA mismatch: ' + name)
            pulled = True
            report['identity_after'] = installed_identity(args.serial, runner)
            if report['identity_after'] != baseline or digest(RECEIPT) != receipt_sha:
                raise RuntimeError('Working identity/receipt changed during compile')
            # Repeat local validation to catch baseline edits during the build.
            if candidate_sources(json.loads(RECEIPT.read_text()), args.serial,args.variant) != files:
                raise RuntimeError('Candidate sources changed during compile')
            if status.get('state') != 'complete' or status['exit_code'] != 0:
                raise RuntimeError('Target compile failed: ' + str(status.get('error', status['exit_code'])))
            report['candidate_firmware_sha256'] = artifacts['sketch.ino.bin']['sha256']
            report['ok'] = True
        except BaseException as exc:
            report['error'] = type(exc).__name__ + ': ' + str(exc)
        finally:
            if staged and completed and pulled:
                try:
                    board.shell('python3', '-c', 'import shutil,sys;shutil.rmtree(sys.argv[1])', stage)
                    report['stage_removed'] = True
                except Exception as exc:
                    report['cleanup_error'] = str(exc)
            report['remaining_stage'] = stage if staged and not report['stage_removed'] else None
            save()
    print(json.dumps({k: report.get(k) for k in ('ok', 'error', 'candidate_firmware_sha256', 'remaining_stage')}))
    return 0 if report['ok'] else 1


if __name__ == '__main__':
    raise SystemExit(main())

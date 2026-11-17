"""Build a source-bound private ADC8/72 relay on Q; never deploy it."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import uuid

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from experiments.v20.adc8_22_profile.profile import candidate
from monitor.v20.board_owner import board_owner
from monitor.v20.io.live_connection import installed_identity
from monitor.v20.q_support.board import Board, source_files
from monitor.v20.q_support.prepare import atomic_report
from monitor.v20.q_support.working_pair import RECEIPT
from tools.trial_wav_current_v20 import validate_build

MAX_SOURCE = 2 * 1024 * 1024
MAX_LOG = 1024 * 1024
MAX_BIN = 8 * 1024 * 1024


def hashes(files):
    return {name: hashlib.sha256(data).hexdigest() for name, data in files.items()}


def prepare(sketch, relay, receipt, variant="rate-22"):
    """Pure preparation and receipt binding; values are bytes."""
    if hashes(relay) != receipt['relay_sources']:
        raise ValueError('Relay sources do not match receipt')
    for name in ('native_profiles.h', 'high_rate_profile.h'):
        if hashlib.sha256(sketch[name]).hexdigest() != receipt['v20_sources']['sketch/' + name]:
            raise ValueError('Sketch profile header does not match receipt')
    if any('/' in name or name in ('.', '..') for name in relay):
        raise ValueError('Nested or invalid relay source name')
    if sum(map(len, relay.values())) > MAX_SOURCE:
        raise ValueError('Relay source size exceeds bound')
    if variant == 'rate-22':
        _, changed = candidate({k: v.decode() for k, v in sketch.items()},
                               {k: v.decode() for k, v in relay.items()})
        result = {k: v.encode() for k, v in changed.items()}
    elif variant in ('higher-rates', 'higher-rates15', 'higher-rates-spi42','higher-rates-poll250','higher-rates-pack8','higher-rates-rearm','higher-rates-pack8-timing','higher-rates-pack8-efficient','higher-rates-batch','higher-rates-fault','higher-rates-fault-timing','higher-rates-fault-accept','higher-rates-fault-spin','higher-rates-detail-spin','higher-rates-2500','higher-rates-2500-detail'):
        if variant in ('higher-rates','higher-rates-spi42','higher-rates-poll250','higher-rates-pack8','higher-rates-rearm','higher-rates-pack8-timing','higher-rates-pack8-efficient','higher-rates-batch','higher-rates-fault','higher-rates-fault-timing','higher-rates-fault-accept','higher-rates-fault-spin','higher-rates-detail-spin','higher-rates-2500','higher-rates-2500-detail'):
            from experiments.v20.higher_rates.profile import profiles
        else:
            from experiments.v20.higher_rates15.profile import profiles
        _, result = profiles(sketch, relay)
        if variant in ('higher-rates-2500','higher-rates-2500-detail','higher-rates-detail-spin'):
            from experiments.v20.adc8_fault_diagnostic.stage import add_2500_profiles
            add_2500_profiles(result)
    else:
        raise ValueError('Unknown private variant')
    expected={'native_profiles.h', 'high_rate_profile.h'}
    if variant=='higher-rates-spi42':
        from experiments.v20.radio_spi42.stage import candidate as clock_candidate
        result=clock_candidate(result);expected.add('unoq_config_stream.c')
    if variant in ('higher-rates-fault-timing','higher-rates-fault-accept','higher-rates-fault-spin','higher-rates-detail-spin'):
        from experiments.v20.relay_timing.stage import candidate_2424
        result=candidate_2424(result);expected.add('unoq_config_stream.c')
    if variant=='higher-rates-fault-accept':
        from experiments.v20.accept_throttle.stage import candidate as accept_candidate
        result=accept_candidate(result)
    if variant in ('higher-rates-fault-spin','higher-rates-detail-spin'):
        from experiments.v20.ready_spin.stage import candidate as spin_candidate
        result=spin_candidate(result);expected.add('base_verifier.c')
    if variant=='higher-rates-pack8-timing':
        from experiments.v20.relay_timing.stage import candidate as timing_candidate
        result=timing_candidate(result);expected.add('unoq_config_stream.c')
    if variant=='higher-rates-batch':
        from experiments.v20.relay_batch_send.stage import candidate as batch_candidate
        result=batch_candidate(result);expected.update(('unoq_config_stream.c','frame_send_batch.h'))
    if variant=='higher-rates-pack8-efficient':
        from experiments.v20.relay_word_ping.stage import candidate as word_candidate
        from experiments.v20.relay_batch_send.stage import candidate as batch_candidate
        result=batch_candidate(word_candidate(result))
        expected.update(('base_verifier.c','unoq_config_stream.c','frame_send_batch.h'))
    if sum(map(len,result.values()))>MAX_SOURCE:raise ValueError('Candidate sources exceed bound')
    if {k for k in set(relay)|set(result) if relay.get(k)!=result.get(k)} != expected:
        raise ValueError('Unexpected relay source changes')
    return result


def validate_firmware(path, serial, variant="rate-22"):
    build = validate_build(path, serial)
    expected={'higher-rates-fault-accept':'higher-rates-fault','higher-rates-detail-spin':'higher-rates-2500-detail','higher-rates-fault-spin':'higher-rates-fault','higher-rates-fault-timing':'higher-rates-fault','higher-rates-spi42':'higher-rates','higher-rates-pack8-timing':'higher-rates-pack8','higher-rates-pack8-efficient':'higher-rates-pack8','higher-rates-batch':'higher-rates'}.get(variant,variant)
    if build.get('variant') != expected or variant not in ('rate-22', 'higher-rates', 'higher-rates15','higher-rates-spi42','higher-rates-poll250','higher-rates-pack8','higher-rates-rearm','higher-rates-pack8-timing','higher-rates-pack8-efficient','higher-rates-batch','higher-rates-fault','higher-rates-fault-timing','higher-rates-fault-accept','higher-rates-fault-spin','higher-rates-detail-spin','higher-rates-2500','higher-rates-2500-detail'):
        raise ValueError('A validated matching firmware build is required')
    return build


# The status is written only after both docker processes have exited. A lost
# client or interrupted supervisor leaves the unique stage intact for inspection.
JOB = r'''import hashlib,json,pathlib,subprocess,sys
root=pathlib.Path(sys.argv[1]); token=sys.argv[2]; uid=sys.argv[3]; expected=sys.argv[4]
status={'state':'running','control':None,'candidate':None}
def save():
 p=root/'status.tmp';p.write_text(json.dumps(status));p.replace(root/'status.json')
def run(label):
 name='arduscopio-rate22-'+label+'-'+token
 cmd=['docker','run','--rm','--name',name,'--network','none','--user',uid,'--cap-drop','ALL','--security-opt','no-new-privileges','-v',str(root)+':/build','q-gcc','cc','-O2','-std=c11','-Wall','-Wextra','-Werror','/build/'+label+'/unoq_config_stream.c','-lm','-o','/build/'+('control.bin' if label=='control' else 'relay.bin')]
 p=subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
 written=0;truncated=False
 with (root/(label+'.log')).open('wb') as out:
  while True:
   block=p.stdout.read(65536)
   if not block:break
   room=max(0,1048576-written);out.write(block[:room]);written+=min(room,len(block));truncated|=len(block)>room
 code=p.wait();result={'exit_code':code,'log_truncated':truncated}
 binary=root/('control.bin' if label=='control' else 'relay.bin')
 if code==0:
  if not binary.is_file() or binary.stat().st_size>8388608:raise RuntimeError('Compiler output missing or too large')
  result['sha256']=hashlib.sha256(binary.read_bytes()).hexdigest();result['bytes']=binary.stat().st_size
 return result
save()
try:
 status['control']=run('control');save()
 if status['control']['exit_code']!=0 or status['control'].get('sha256')!=expected:raise RuntimeError('Control relay differs from installed binary')
 status['candidate']=run('candidate');save()
 if status['candidate']['exit_code']!=0:raise RuntimeError('Candidate compile failed')
 status['ok']=True
except Exception as exc:status['ok']=False;status['error']=repr(exc)
status['state']='complete';save()
'''


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--serial', required=True)
    parser.add_argument('--variant', choices=('rate-22', 'higher-rates', 'higher-rates15','higher-rates-spi42','higher-rates-poll250','higher-rates-pack8','higher-rates-rearm','higher-rates-pack8-timing','higher-rates-pack8-efficient','higher-rates-batch','higher-rates-fault','higher-rates-fault-timing','higher-rates-fault-accept','higher-rates-fault-spin','higher-rates-detail-spin','higher-rates-2500','higher-rates-2500-detail'), default='rate-22')
    parser.add_argument('--firmware-build-report', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args(argv)
    output = args.output.resolve()
    if output.exists() or not output.is_relative_to((ROOT/'diagnosticos/resultados_v20').resolve()):
        parser.error('Choose a new directory under diagnosticos/resultados_v20')
    # No board lease or remote access before every local gate succeeds.
    build = validate_firmware(args.firmware_build_report, args.serial, args.variant)
    receipt = json.loads(RECEIPT.read_text())
    folder = ROOT/'arduino/v20/relay'
    relay = {p.relative_to(folder).as_posix(): p.read_bytes() for p in source_files(folder)}
    sketch_dir = ROOT/'arduino/v20/oscilloscope/sketch'
    sketch = {n: (sketch_dir/n).read_bytes() for n in ('native_profiles.h', 'high_rate_profile.h')}
    changed = prepare(sketch, relay, receipt, args.variant)
    if any(build['candidate_sources'].get(n) != hashlib.sha256(changed[n]).hexdigest()
           for n in ('native_profiles.h', 'high_rate_profile.h')):
        raise ValueError('Firmware and relay candidate profile headers differ')
    receipt_sha = hashlib.sha256(RECEIPT.read_bytes()).hexdigest()
    output.mkdir(parents=True, exist_ok=False)
    token = uuid.uuid4().hex
    stage = '/tmp/arduscopio-rate22-relay-' + token
    report = dict(ok=False, private=True, promoted=False, deploys=False, version=20, variant=args.variant,
                  stage=stage, stage_removed=False, receipt_sha256=receipt_sha,
                  firmware_build_report_sha256=build['build_report_sha256'],
                  candidate_firmware_sha256=build['candidate_firmware_sha256'],
                  baseline_relay_sources=hashes(relay), candidate_relay_sources=hashes(changed))
    save = lambda: atomic_report(output/'report.json', report)
    save()
    board = Board(json.loads((ROOT/'arduino/v20/unoq.json').read_text()))
    board.serial = args.serial
    with board_owner(args.serial, 'compile isolated rate22 relay'):
        complete = False
        created = False
        try:
            identity = installed_identity(args.serial)
            report['identity_before'] = identity
            if identity != receipt['identity']:
                raise RuntimeError('Installed identity differs from receipt')
            if 'ESTAB' in board.shell('ss', '-tn', 'sport', '=', ':8766', capture=True).stdout:
                raise RuntimeError('TCP reader active')
            report['compiler_image'] = json.loads(board.shell('docker', 'image', 'inspect', 'q-gcc', capture=True).stdout)[0]['Id']
            uid = board.shell('id', '-u', capture=True).stdout.strip()
            gid = board.shell('id', '-g', capture=True).stdout.strip()
            if not uid.isdigit() or not gid.isdigit(): raise RuntimeError('Invalid compiler user')
            board.shell('mkdir', '-m', '700', stage); created = True
            board.shell('mkdir', stage+'/control', stage+'/candidate')
            with tempfile.TemporaryDirectory() as tmp:
                local = Path(tmp)
                for label, files in (('control', relay), ('candidate', changed)):
                    for name, data in files.items():
                        path = local/name; path.write_bytes(data)
                        board.run('push', str(path), stage+'/'+label+'/'+name, capture=True)
            save()
            board.shell('python3', '-c', JOB, stage, token, uid+':'+gid, identity['relay_sha256'], capture=True)
            status = json.loads(board.shell('cat', stage+'/status.json', capture=True).stdout)
            if status.get('state') != 'complete': raise RuntimeError('Compiler completion unknown')
            complete = True
            report['remote_status'] = status
            for label, name, bound in (('control','control.bin',MAX_BIN), ('candidate','relay.bin',MAX_BIN), ('control','control.log',MAX_LOG), ('candidate','candidate.log',MAX_LOG)):
                meta = status.get(label) or {}
                if name.endswith('.bin') and 'sha256' not in meta: continue
                if name.endswith('.log') and not meta: continue
                size = int(board.shell('stat', '-c', '%s', stage+'/'+name, capture=True).stdout.strip())
                if size > bound: raise RuntimeError('Remote artifact exceeds bound')
                board.run('pull', stage+'/'+name, str(output/name), capture=True)
                if (output/name).stat().st_size != size: raise RuntimeError('Artifact transfer size differs')
                if name.endswith('.bin') and hashlib.sha256((output/name).read_bytes()).hexdigest() != meta['sha256']:
                    raise RuntimeError('Artifact transfer hash differs')
            report['identity_after'] = installed_identity(args.serial)
            if report['identity_after'] != identity: raise RuntimeError('Installed pair changed during build')
            if status.get('ok') is not True: raise RuntimeError(status.get('error', 'Compiler failed'))
            report['candidate_relay_sha256'] = status['candidate']['sha256']
            report['ok'] = True
        except Exception as exc:
            report['error'] = f'{type(exc).__name__}: {exc}'
        finally:
            if created and complete:
                try:
                    board.shell('rm', '-rf', '--', stage)
                    report['stage_removed'] = True
                except Exception as exc:
                    report['ok'] = False; report['cleanup_error'] = str(exc)
            save()
    print(json.dumps({k: report.get(k) for k in ('ok', 'error', 'candidate_relay_sha256', 'stage_removed')}))
    return 0 if report['ok'] else 1


if __name__ == '__main__': sys.exit(main())

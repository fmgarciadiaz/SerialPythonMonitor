"""Exact private working V20 pair; never grants acceptance or deploys Q."""
import hashlib
import json
from pathlib import Path
import re
from monitor.v20.memory_contract import load_contract, verify_runner
from monitor.v20.q_support.board import source_files
from monitor.v20.local_files import require_local

ROOT=Path(__file__).resolve().parents[3]
RECEIPT=Path(__file__).with_name('working_pair.json')
APP='scope-v20-20261031-225916-main-1'
PROOF='diagnosticos/resultados_v20/storage_lifetime_cycle_20261101/report.json'
CHECKS=('accepted_identity_equal','sources_exact','snapshot_equal','continuous',
        'integrity_ok','cpu_equal','relay_configuration_verified')


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def manifest(folder):
    return {p.relative_to(folder).as_posix():digest(p) for p in source_files(folder)}


def checked_relay_update(update, identity, old_identity, parent, build):
    """Validate the paired relay build and return its source manifest."""
    value=update.get('relay_build_report')
    if not isinstance(value,str): raise RuntimeError('Informe de relay V20 inválido')
    path=Path(value).resolve()
    if not path.is_relative_to((ROOT/'diagnosticos/resultados_v20').resolve()) or path.name!='report.json':
        raise RuntimeError('Informe de relay V20 inválido')
    binary=path.parent/'relay.bin'
    require_local([path,binary])
    if digest(path)!=update.get('relay_build_report_sha256'):
        raise RuntimeError('Informe de relay V20 cambió')
    report=json.loads(path.read_text())
    before=parent.get('relay_sources'); after=report.get('candidate_relay_sources')
    changes={'native_profiles.h','high_rate_profile.h'}
    status=report.get('remote_status',{})
    if (not isinstance(before,dict) or not isinstance(after,dict) or set(before)!=set(after)
            or not changes.issubset(before)
            or {k for k in before if before[k]!=after[k]}!=changes
            or any(not isinstance(k,str) or '/' in k or not isinstance(v,str)
                   or not re.fullmatch('[0-9a-f]{64}',v) for k,v in after.items())
            or report.get('baseline_relay_sources')!=before
            or any(after[k]!=build.get('candidate_sources',{}).get(k) for k in changes)
            or report.get('version')!=20 or report.get('private') is not True
            or report.get('promoted') is not False or report.get('deploys') is not False
            or report.get('ok') is not True or report.get('stage_removed') is not True
            or report.get('identity_before')!=old_identity or report.get('identity_after')!=old_identity
            or report.get('receipt_sha256')!=update['parent_receipt']['sha256']
            or report.get('firmware_build_report_sha256')!=update['build_report_sha256']
            or report.get('candidate_firmware_sha256')!=identity['firmware_sha256']
            or report.get('candidate_relay_sha256')!=identity['relay_sha256']
            or status.get('state')!='complete' or status.get('ok') is not True
            or status.get('control',{}).get('exit_code')!=0
            or status.get('control',{}).get('sha256')!=old_identity['relay_sha256']
            or status.get('candidate',{}).get('exit_code')!=0
            or status.get('candidate',{}).get('sha256')!=identity['relay_sha256']
            or digest(binary)!=identity['relay_sha256']):
        raise RuntimeError('Build de relay V20 inválido')
    return after


def checked_update(update, proof, identity, *, receipt=None, seen=None):
    """Bind the private replacement to its immutable build and restored trial."""
    keys={'build_report','build_report_sha256','trial_report','trial_report_sha256',
          'baseline_sources','baseline_firmware_sha256'}
    paired_keys={'relay_build_report','relay_build_report_sha256'}
    if not isinstance(update,dict) or set(update) not in (keys, keys|{'parent_receipt'}, keys|{'parent_receipt'}|paired_keys):
        raise RuntimeError('Actualización privada V20 inválida')
    paths=[]
    for name in ('build_report','trial_report'):
        value=update[name]
        if not isinstance(value,str):raise RuntimeError('Ruta de informe V20 inválida')
        path=Path(value).resolve()
        if not path.is_relative_to((ROOT/'diagnosticos/resultados_v20').resolve()) or path.name!='report.json':
            raise RuntimeError('Ruta de informe V20 inválida')
        paths.append(path)
    build_path,trial_path=paths
    binary=build_path.parent/'sketch.ino.bin'
    require_local([*paths,binary])
    if any(digest(path)!=update[name+'_sha256'] for name,path in zip(('build_report','trial_report'),paths)):
        raise RuntimeError('Informe de actualización V20 cambió')
    build=json.loads(build_path.read_text());trial=json.loads(trial_path.read_text())
    baseline=update['baseline_sources'];baseline_fw=update['baseline_firmware_sha256']
    paired='relay_build_report' in update
    old_identity=build.get('identity_before') if paired else dict(identity,firmware_sha256=baseline_fw)
    if (not isinstance(old_identity,dict) or set(old_identity)!=set(identity)
            or old_identity.get('board_serial')!=identity['board_serial'] or old_identity.get('app')!=identity['app']
            or old_identity.get('firmware_sha256')!=baseline_fw):
        raise RuntimeError('Identidad base V20 inválida')
    parent_ref=update.get('parent_receipt')
    if parent_ref is None:
        expected_sources=proof.get('v20_sources')
        if (baseline_fw!=proof.get('firmware_before') or identity.get('relay_sha256')!=proof.get('relay_sha256')
                or receipt is None or receipt.get('relay_sources')!=proof.get('relay_sources')):
            raise RuntimeError('Firmware base V20 inválido')
    else:
        seen=set() if seen is None else seen
        if (not isinstance(parent_ref,dict) or set(parent_ref)!={'path','sha256'}
                or not isinstance(parent_ref['path'],str) or not isinstance(parent_ref['sha256'],str)
                or not re.fullmatch('[0-9a-f]{64}',parent_ref['sha256'])):
            raise RuntimeError('Recibo padre V20 inválido')
        parent_path=Path(parent_ref['path']).resolve()
        if (not parent_path.is_relative_to((ROOT/'respaldos/parejas').resolve())
                or parent_path.name!='working_pair.json' or parent_path in seen or len(seen)>=4):
            raise RuntimeError('Cadena de recibos V20 inválida')
        require_local([parent_path])
        if digest(parent_path)!=parent_ref['sha256']:
            raise RuntimeError('Recibo padre V20 cambió')
        parent=json.loads(parent_path.read_text())
        if (receipt is None or parent.get('schema')!=1 or parent.get('version')!=20
                or parent.get('private') is not True or parent.get('promoted') is not False
                or parent.get('public_rates_changed') is not False or parent.get('identity')!=old_identity
                or any(parent.get(k)!=receipt.get(k) for k in
                       (('source_report','source_report_sha256','memory_contract') if paired else
                        ('source_report','source_report_sha256','memory_contract','relay_sources')))
                or not isinstance(parent.get('firmware_update'),dict)):
            raise RuntimeError('Identidad o prueba del recibo padre V20 inválida')
        activation=Path(parent.get('activation_report','')).resolve()
        if not activation.is_relative_to((ROOT/'diagnosticos/resultados_v20').resolve()):
            raise RuntimeError('Activación padre V20 inválida')
        require_local([activation])
        if (digest(activation)!=parent.get('activation_report_sha256')
                or _receipt_from_report(activation)!=parent):
            raise RuntimeError('Activación padre V20 cambió')
        expected_sources=checked_update(parent['firmware_update'],proof,old_identity,
                                        receipt=parent,seen=seen|{parent_path})
        if parent.get('v20_sources')!=expected_sources or build.get('receipt_sha256')!=parent_ref['sha256']:
            raise RuntimeError('Build no vinculado al recibo padre V20')
        parent_build=json.loads(Path(parent['firmware_update']['build_report']).read_text())
        if parent_build.get('variant')!=('ping-words' if paired else 'chunk-copy'):
            raise RuntimeError('Base privada V20 inválida')
        if paired:
            checked_relay_update(update,identity,old_identity,parent,build)
    candidate=build.get('candidate_sources')
    if (not isinstance(baseline,dict) or not isinstance(candidate,dict) or not candidate
            or any(not isinstance(n,str) or '/' in n or n in ('.','..') or not isinstance(h,str)
                   or not re.fullmatch('[0-9a-f]{64}',h) for n,h in candidate.items())
            or expected_sources!=baseline
            or build.get('baseline_sources')!=baseline or build.get('identity_before')!=old_identity
            or build.get('identity_after')!=old_identity or build.get('version')!=20
            or build.get('ok') is not True or build.get('private') is not True
            or build.get('promoted') is not False or build.get('deploys') is not False
            or build.get('variant')!=('rate-22' if paired else 'ping-words' if parent_ref else 'chunk-copy') or build.get('stage_removed') is not True
            or build.get('candidate_firmware_sha256')!=identity['firmware_sha256']
            or build.get('remote_status',{}).get('state')!='complete'
            or build.get('remote_status',{}).get('exit_code')!=0
            or build.get('remote_status',{}).get('control',{}).get('matches_installed') is not True
            or build.get('remote_status',{}).get('control',{}).get('sha256')!=baseline_fw
            or build.get('remote_status',{}).get('artifacts',{}).get('sketch.ino.bin',{}).get('sha256')!=identity['firmware_sha256']
            or digest(binary)!=identity['firmware_sha256']):
        raise RuntimeError('Build de actualización V20 inválido')
    sources={k:v for k,v in baseline.items() if not k.startswith('sketch/')}
    sources.update({'sketch/'+k:v for k,v in candidate.items()})
    if parent_ref is not None:
        before={k[7:]:v for k,v in baseline.items() if k.startswith('sketch/')}
        if paired:
            changed={'sketch.ino','native_profiles.h','high_rate_profile.h','sample_packing.h'}
            added={'frame_copy.h','pack8.h'}
            valid=(not added.intersection(before) and set(candidate)==set(before)|added
                   and changed.issubset(before)
                   and {k for k in before if candidate[k]!=before[k]}==changed)
        else:
            valid=(set(candidate)==set(before)|{'ping_words.h'} and 'ping_words.h' not in before
                   and 'benchmark_protocol.h' in before
                   and candidate.get('benchmark_protocol.h')!=before['benchmark_protocol.h']
                   and all(candidate[k]==v for k,v in before.items() if k!='benchmark_protocol.h'))
        if not valid: raise RuntimeError('Fuentes de actualización V20 inválidas')
    cases=trial.get('cases',[])
    rf=any(c.get('bits')==8 and c.get('rate')==(2222222 if paired else 2000000) and c.get('metrics',{}).get('integrity_pass') is True for c in cases)
    long_radio=any(c.get('scenario')=='native_gui_radio_a0_after_rf' and c.get('seconds',0)>=120
                   and (not paired or (c.get('bits')==8 and c.get('rate')==2222222))
                   and c.get('metrics',{}).get('integrity_pass') is True
                   and c.get('metrics',{}).get('gui',{}).get('radio_hold_seconds',0)>=120 for c in cases)
    trial_id=trial.get('private_identity',{})
    if (trial.get('version')!=20 or trial.get('private') is not True or trial.get('promoted') is not False
            or trial.get('ok') is not True or trial.get('restored') is not True or trial.get('pending') is not False
            or trial.get('restoration',{}).get('hardware_restored') is not True
            or trial.get('build_report_sha256')!=update['build_report_sha256']
            or trial.get('baseline',{}).get('identity')!=old_identity
            or trial_id.get('board_serial')!=identity['board_serial'] or trial_id.get('relay_sha256')!=identity['relay_sha256']
            or trial_id.get('firmware_sha256')!=identity['firmware_sha256']
            or trial.get('launch_payload',{}).get('firmware_sha256')!=identity['firmware_sha256']
            or {k:v for k,v in trial.get('launch_payload',{}).get('sources',{}).items() if k.startswith('sketch/')}!={k:v for k,v in sources.items() if k.startswith('sketch/')}
            or (paired and trial.get('launch_payload',{}).get('paired_relay_sha256')!=identity['relay_sha256'])
            or (paired and trial.get('launch_payload',{}).get('relay_report_sha256')!=update['relay_build_report_sha256'])
            or not rf or not long_radio):
        raise RuntimeError('Prueba larga restaurada V20 requerida')
    return sources


def checked_local(receipt,serial):
    identity=receipt.get('identity',{})
    if (receipt.get('schema')!=1 or receipt.get('version')!=20 or receipt.get('private') is not True
            or receipt.get('promoted') is not False or receipt.get('public_rates_changed') is not False
            or identity.get('app')!=APP or identity.get('board_serial')!=serial
            or set(identity)!=set(('board_serial','app','firmware_sha256','relay_sha256'))
            or any(not isinstance(identity.get(k),str) or not re.fullmatch('[0-9a-f]{64}',identity[k])
                   for k in ('firmware_sha256','relay_sha256'))):
        raise RuntimeError('Recibo privado de trabajo V20 inválido')
    proof_path=Path(receipt['source_report']).resolve()
    if proof_path!=(ROOT/PROOF).resolve():
        raise RuntimeError('Prueba original V20 cambió')
    # A cloud-only source hash must never become an unbounded read while a
    # connection/recovery action holds the board lease. No Q operation here.
    local_paths=[proof_path,proof_path.parent/'relay.bin',ROOT/'arduino/v20/unoq.json']
    for folder in (ROOT/'arduino/v20/oscilloscope',ROOT/'arduino/v20/relay'):
        local_paths.extend(source_files(folder))
    activation=Path(receipt.get('activation_report','')).resolve()
    if activation.is_relative_to(ROOT/'diagnosticos/resultados_v20'):local_paths.append(activation)
    require_local(local_paths)
    if digest(proof_path)!=receipt.get('source_report_sha256'):
        raise RuntimeError('Prueba original V20 cambió')
    proof=json.loads(proof_path.read_text())
    if (proof.get('private') is not True or proof.get('promoted') is not False or proof.get('version')!=20
            or proof.get('ok') is not True or proof.get('restoration',{}).get('ok') is not True
            or proof.get('ready_no_yield',False) is not False or proof.get('tcp_queue_recovery',False) is not False
            or len(proof.get('cases',[]))<2 or any(c.get('state')!='complete'
                or c.get('metrics',{}).get('integrity_pass') is not True for c in proof['cases'])
            or proof.get('baseline',{}).get('identity',{}).get('board_serial')!=serial):
        raise RuntimeError('Prueba física original/restaurada V20 requerida')
    contract=load_contract()
    if receipt.get('memory_contract')!=contract or proof.get('memory_contract')!=contract:
        raise RuntimeError('Contrato BSP V20 cambió')
    update=receipt.get('firmware_update')
    updated_sources=checked_update(update,proof,identity,receipt=receipt) if update is not None else None
    paired=update is not None and 'relay_build_report' in update
    if paired:
        parent=json.loads(Path(update['parent_receipt']['path']).read_text())
        build=json.loads(Path(update['build_report']).read_text())
        updated_relay=checked_relay_update(update,identity,parent['identity'],parent,build)
    else: updated_relay=proof.get('relay_sources')
    for name,folder in (('v20_sources',ROOT/'arduino/v20/oscilloscope'),('relay_sources',ROOT/'arduino/v20/relay')):
        actual=manifest(folder)
        if receipt.get(name)!=actual or (updated_sources if name=='v20_sources' and update is not None else updated_relay if name=='relay_sources' else proof.get(name))!=actual:
            raise RuntimeError('Fuentes V20 difieren de la prueba: '+name)
    if ((update is None and identity['firmware_sha256']!=proof.get('firmware_before')) or (not paired and identity['relay_sha256']!=proof.get('relay_sha256'))
            or digest(proof_path.parent/'relay.bin')!=proof.get('relay_sha256')):
        raise RuntimeError('Binarios V20 difieren de la prueba')
    return dict(identity)


def _receipt_from_report(path):
    path=Path(path).resolve()
    if not path.is_relative_to(ROOT/'diagnosticos/resultados_v20'):
        raise RuntimeError('Informe de activación V20 requerido')
    report=json.loads(path.read_text())
    if (report.get('ok') is not True or report.get('private') is not True or report.get('promoted') is not False
            or report.get('private_firmware_activated') is not True or report.get('error') or report.get('restoration')
            or report.get('restoring') or report.get('cancelling') or report.get('state_uncertain')
            or any(report.get('private_verification',{}).get(k) is not True for k in CHECKS)):
        raise RuntimeError('Activación V20 verificada requerida')
    proof=json.loads(Path(report['source_report']).read_text())
    receipt=dict(schema=1,version=20,private=True,promoted=False,public_rates_changed=False,
                 identity=report['private_identity'],source_report=report['source_report'],
                 source_report_sha256=report['source_report_sha256'],memory_contract=report['memory_contract'],
                 v20_sources=report['v20_sources'],relay_sources=report.get('relay_sources',proof['relay_sources']),
                 activation_report=str(path),activation_report_sha256=digest(path))
    if 'firmware_update' in report:receipt['firmware_update']=report['firmware_update']
    return receipt


def receipt_from_report(path,serial):
    receipt=_receipt_from_report(path)
    checked_local(receipt,serial)
    return receipt


def working_identity(serial,runner,*,path=None):
    receipt_path=RECEIPT if path is None else Path(path)
    require_local([receipt_path])
    receipt=json.loads(receipt_path.read_text())
    expected=checked_local(receipt,serial)
    activation=Path(receipt['activation_report']).resolve()
    if (not activation.is_relative_to(ROOT/'diagnosticos/resultados_v20')
            or digest(activation)!=receipt.get('activation_report_sha256')
            or receipt_from_report(activation,serial)!=receipt):
        raise RuntimeError('Informe de activación V20 cambió')
    verify_runner(serial,runner)
    return expected

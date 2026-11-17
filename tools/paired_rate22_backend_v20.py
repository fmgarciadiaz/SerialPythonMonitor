"""Private V20 trial backend binding a verified firmware and relay build."""
import copy
import hashlib
import json
from pathlib import Path
import re
import shlex
import tempfile
import zipfile

from monitor.v20.q_support.board import Board, source_files
from monitor.v20.q_support.working_pair import RECEIPT
from tools.build_rate22_relay_v20 import ROOT, prepare, hashes
from tools.trial_wav_current_v20 import JOB, WavTrialBackend, app_files, digest


def validate_relay(reportpath, firmwarebuild, serial):
    """Validate local immutable proof and binaries before board ownership."""
    path = Path(reportpath).resolve()
    if not path.is_relative_to((ROOT/'diagnosticos/resultados_v20').resolve()):
        raise ValueError('Local V20 relay build report required')
    report = json.loads(path.read_text())
    receipt = json.loads(RECEIPT.read_text())
    identity = receipt['identity']
    folder = ROOT/'arduino/v20/relay'
    relay = {p.relative_to(folder).as_posix(): p.read_bytes() for p in source_files(folder)}
    sketch_dir = ROOT/'arduino/v20/oscilloscope/sketch'
    sketch = {n: (sketch_dir/n).read_bytes() for n in ('native_profiles.h','high_rate_profile.h')}
    firmware_variant=firmwarebuild.get('variant','rate-22')
    relay_variant=report.get('variant',firmware_variant)
    if relay_variant!=firmware_variant and (firmware_variant,relay_variant) not in {('higher-rates-fault','higher-rates-fault-accept'),('higher-rates-2500-detail','higher-rates-detail-spin'),('higher-rates-fault','higher-rates-fault-spin'),('higher-rates-fault','higher-rates-fault-timing'),('higher-rates','higher-rates-spi42'),('higher-rates-pack8','higher-rates-pack8-timing'),('higher-rates-pack8','higher-rates-pack8-efficient'),('higher-rates','higher-rates-batch')}:
        raise ValueError('Relay variant does not match firmware')
    changed = prepare(sketch, relay, receipt, variant=relay_variant)
    status = report.get('remote_status', {})
    control = status.get('control') or {}
    built = status.get('candidate') or {}
    if (firmwarebuild.get('variant') not in ('rate-22','higher-rates','higher-rates15','higher-rates-poll250','higher-rates-pack8','higher-rates-rearm','higher-rates-fault','higher-rates-2500','higher-rates-2500-detail') or identity['board_serial'] != serial
        or firmwarebuild.get('identity_before') != identity or firmwarebuild.get('identity_after') != identity
        or report.get('ok') is not True or report.get('private') is not True
        or report.get('promoted') is not False or report.get('deploys') is not False
        or report.get('version') != 20 or report.get('stage_removed') is not True
        or report.get('identity_before') != identity or report.get('identity_after') != identity
        or report.get('receipt_sha256') != digest(RECEIPT)
        or report.get('firmware_build_report_sha256') != firmwarebuild.get('build_report_sha256')
        or report.get('candidate_firmware_sha256') != firmwarebuild.get('candidate_firmware_sha256')
        or report.get('baseline_relay_sources') != hashes(relay)
        or report.get('candidate_relay_sources') != hashes(changed)
        or any(firmwarebuild.get('candidate_sources', {}).get(n) != hashlib.sha256(changed[n]).hexdigest()
               for n in ('native_profiles.h','high_rate_profile.h'))
        or status.get('state') != 'complete' or status.get('ok') is not True
        or control.get('exit_code') != 0 or control.get('sha256') != identity['relay_sha256']
        or built.get('exit_code') != 0 or built.get('sha256') != report.get('candidate_relay_sha256')):
        raise ValueError('Relay build proof does not bind the verified firmware and receipt')
    binary = path.parent/'relay.bin'
    if not binary.is_file() or binary.stat().st_size > 8*1024*1024 or digest(binary) != built['sha256']:
        raise ValueError('Candidate relay binary differs from proof')
    return dict(report, relay_report_sha256=digest(path), relay_binary=str(binary))


def _replace(job, before, after):
    if job.count(before) != 1:
        raise ValueError('Private trial supervisor anchor changed')
    return job.replace(before, after, 1)


def paired_job(job=JOB):
    old = "def policy(info):\n h=copy.deepcopy(info['HostConfig']);c=copy.deepcopy(info['Config'])\n c.pop('Hostname',None);c.pop('Domainname',None);c['Image']=info['Image']\n return c,h"
    new = """def policy(info,new=False):
 h=copy.deepcopy(info['HostConfig']);c=copy.deepcopy(info['Config'])
 c.pop('Hostname',None);c.pop('Domainname',None);c['Image']=info['Image']
 if new:
  old=baseline['relay_binary'];replacement=cfg['paired_relay_path'];matched=0
  if h.get('Binds') is not None:
   for i,b in enumerate(h['Binds']):
    if b.startswith(old+':'):h['Binds'][i]=replacement+b[len(old):];matched+=1
  for m in h.get('Mounts') or []:
   if m.get('Source')==old:m['Source']=replacement;matched+=1
  if not matched:raise RuntimeError('Original relay binary mount missing')
 return c,h"""
    job = _replace(job, old, new)
    job = _replace(job, "c,h=policy(baseline['relay']);c['HostConfig']=h", "c,h=policy(baseline['relay'],True);c['HostConfig']=h")
    job = _replace(job, "expected_c,expected_h=policy(baseline['relay']);actual_c,actual_h=policy(inspect(candidate))", "expected_c,expected_h=policy(baseline['relay'],True);actual_c,actual_h=policy(inspect(candidate))")
    anchor = " check_original()\n if not inspect(baseline['relay']['Id'])['State']['Running']"
    replacement = " check_original()\n if cfg['paired_relay_path']!=str(folder/'relay.bin') or sha(cfg['paired_relay_path'])!=cfg['paired_relay_sha256']:raise RuntimeError('Private relay binary changed')\n if not inspect(baseline['relay']['Id'])['State']['Running']"
    return _replace(job, anchor, replacement)


class Rate22Backend(WavTrialBackend):
    def __init__(self, serial, relay_report_path):
        super().__init__(serial)
        self.relay_report_path = Path(relay_report_path)

    def _proof(self, build):
        proof=validate_relay(self.relay_report_path,build,self.serial)
        if (build.get('paired_relay_report') != str(self.relay_report_path.resolve()) or
                build.get('paired_relay') != proof):
            raise ValueError('Trial binding does not match relay proof')
        return proof

    def launch_trial(self, baseline, build, folder, token, record=lambda payload:None):
        from monitor.v20.memory_contract import load_contract
        from monitor.v20.q_support.backend import GOVERNOR
        proof = self._proof(build)
        if not re.fullmatch('[0-9a-f]{32}', token) or folder != '/tmp/serialmonitor-v20-recovery-'+token:
            raise ValueError('Unsafe trial folder')
        job = paired_job()
        config=json.loads((ROOT/'arduino/v20/unoq.json').read_text())
        files,sources=app_files(build,self.serial,token)
        private_app='/home/arduino/ArduinoApps/scope-v20-dma-trial-'+token
        payload=dict(baseline=baseline,boot=config['ready_boot'],bsp=load_contract()['bsp_files'],
            token=token,private_app=private_app,private_container=private_app.rsplit('/',1)[-1]+'-main-1',
            candidate_name='serialmonitor-usb-stream-v20-wav-'+token,
            firmware_sha256=build['candidate_firmware_sha256'],sources=sources,
            governor_path=GOVERNOR,governor=self.governor(),
            paired_relay_path=folder+'/relay.bin',paired_relay_sha256=proof['candidate_relay_sha256'],
            relay_report_sha256=proof['relay_report_sha256'],ready_seconds=getattr(self,'ready_seconds',120))
        if not re.fullmatch('[a-z][a-z0-9_-]{0,63}',payload['governor']) or payload['ready_seconds'] not in (120,180,300):
            raise ValueError('Invalid governor or deadline')
        board=Board(config);board.serial=self.serial
        with tempfile.TemporaryDirectory(prefix='rate22-trial-') as temporary:
            archive=Path(temporary)/'app.zip'
            with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED) as out:
                for name,data in files.items():out.writestr(name,data)
            payload['archive_sha256']=digest(archive);record(payload)
            self.remote('mkdir',folder)
            board.run('push',str(archive),folder+'/app.zip',capture=True)
            board.run('push',proof['relay_binary'],payload['paired_relay_path'],capture=True)
            self.remote('chmod','0755',payload['paired_relay_path'])
        # Fully detach all stdio and the session before returning through ADB.
        launcher = ('import subprocess,sys; '
                    'log=open(sys.argv[2]+"/job.log","ab"); '
                    'p=subprocess.Popen(["python3","-u","-c",sys.argv[1],sys.argv[2],sys.argv[3]],'
                    'stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,start_new_session=True); '
                    'print(p.pid)')
        command=shlex.join(['python3','-c',launcher,job,folder,json.dumps(payload)])
        self.remote('sh','-c',command)
        return payload

    def private_identity(self, baseline, build, token, candidate_id):
        from monitor.v20.memory_contract import verify_runner
        from monitor.v20.q_support.backend import _relay_policy_equal
        proof=self._proof(build)
        if not re.fullmatch('[0-9a-f]{32}',token): raise ValueError('Invalid token')
        verify_runner(self.serial,self.runner)
        root='/home/arduino/ArduinoApps/scope-v20-dma-trial-'+token
        path='/tmp/serialmonitor-v20-recovery-'+token+'/relay.bin'
        app=root.rsplit('/',1)[-1]+'-main-1';relay=self.inspect('serialmonitor-usb-stream-v20-wav-'+token)
        private=self.inspect(app);running=self.remote('docker','ps','--format','{{.Names}}').splitlines()
        old=copy.deepcopy(baseline['relay'])
        host=old.get('HostConfig',{})
        if host.get('Binds') is not None:
            host['Binds']=[path+b[len(baseline['relay_binary']):] if b.startswith(baseline['relay_binary']+':') else b for b in host['Binds']]
        if (relay['Id']!=candidate_id or not relay['State']['Running'] or not private['State']['Running'] or
            baseline['identity']['app'] in running or 'serialmonitor-usb-stream-v20' in running or
            [n for n in running if n.startswith('scope-') and n.endswith('-main-1')]!=[app] or
            private['Config']['Labels'].get('com.docker.compose.project.working_dir')!=root+'/.cache' or
            not _relay_policy_equal(old,relay,baseline['relay_binary'],path) or
            self.sha(path)!=proof['candidate_relay_sha256'] or
            self.sha(baseline['relay_binary'])!=baseline['identity']['relay_sha256'] or
            self.sha(root+'/.cache/sketch/sketch.ino.bin')!=build['candidate_firmware_sha256'] or
            self.sha(baseline['firmware'])!=baseline['identity']['firmware_sha256']):
            raise RuntimeError('Private rate22 app/firmware/relay binding failed')
        return dict(baseline['identity'],app=app,firmware_sha256=build['candidate_firmware_sha256'],relay_sha256=proof['candidate_relay_sha256'])

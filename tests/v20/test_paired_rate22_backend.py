import copy
import unittest
from unittest.mock import patch
from pathlib import Path

from tools import paired_rate22_backend_v20 as paired


class PairedBackendTests(unittest.TestCase):
    def test_job_remaps_binds_and_mounts_without_changing_original(self):
        job=paired.paired_job()
        source=job[job.index('def policy(info,new=False):'):job.index('def create():')]
        env={'copy':copy,'baseline':{'relay_binary':'/old/relay'},'cfg':{'paired_relay_path':'/tmp/trial/relay.bin'}}
        exec(source,env)
        original={'HostConfig':{'Binds':['/old/relay:/relay:ro','/else:/x'],
                                 'Mounts':[{'Source':'/old/relay','Target':'/relay'}]},
                  'Config':{'Env':['x']},'Image':'sha'}
        saved=copy.deepcopy(original)
        _, changed=env['policy'](original,True)
        self.assertEqual(changed['Binds'],['/tmp/trial/relay.bin:/relay:ro','/else:/x'])
        self.assertEqual(changed['Mounts'][0]['Source'],'/tmp/trial/relay.bin')
        self.assertEqual(original,saved)
        with self.assertRaises(RuntimeError):env['policy']({'HostConfig':{},'Config':{},'Image':'x'},True)

    def test_job_preserves_original_identity_and_rollback_guards(self):
        job=paired.paired_job()
        self.assertIn("if sha(baseline['relay_binary'])!=baseline['identity']['relay_sha256']",job)
        self.assertIn("sha(cfg['paired_relay_path'])!=cfg['paired_relay_sha256']",job)
        self.assertIn("run('docker','start',baseline['relay']['Id'])",job)
        self.assertIn("cfg.get('ready_seconds',120) not in (120,180,300)",job)
        with self.assertRaises(ValueError):paired.paired_job(paired.JOB.replace('def policy(info):','def changed(info):'))

    def test_wrong_proof_fails_before_commands(self):
        backend=paired.Rate22Backend('serial','/tmp/relay-report')
        with patch.object(paired,'validate_relay',return_value={'candidate_relay_sha256':'abc'}), \
             patch.object(backend,'remote') as remote, patch.object(paired,'Board') as board:
            with self.assertRaises(ValueError):
                backend.launch_trial({}, {'paired_relay_report':str(Path('/tmp/relay-report').resolve()),'paired_relay':{}}, '/tmp/bad','0'*32)
            remote.assert_not_called();board.assert_not_called()

    def test_relay_is_executable_before_supervisor_launch(self):
        backend=paired.Rate22Backend('serial','/tmp/relay-report');token='1'*32
        folder='/tmp/serialmonitor-v20-recovery-'+token
        proof=dict(relay_binary='/tmp/relay.bin',candidate_relay_sha256='a'*64,relay_report_sha256='b'*64)
        events=[]
        with patch.object(backend,'_proof',return_value=proof),patch.object(backend,'governor',return_value='performance'), \
             patch.object(backend,'remote',side_effect=lambda *a:events.append(a)), \
             patch.object(paired,'Board') as board,patch.object(paired,'app_files',return_value=({'app.yaml':b'name'},{})):
            board.return_value.run.side_effect=lambda *a,**k:events.append(a)
            backend.launch_trial({},dict(candidate_firmware_sha256='c'*64),folder,token)
        chmod=events.index(('chmod','0755',folder+'/relay.bin'))
        self.assertTrue(any(e[0]=='push' and e[-1]==folder+'/relay.bin' for e in events[:chmod]))
        self.assertTrue(any(e[:2]==('sh','-c') for e in events[chmod+1:]))
        launch=next(e[2] for e in events[chmod+1:] if e[:2]==('sh','-c'))
        self.assertIn('start_new_session=True',launch)
        self.assertIn('stdin=subprocess.DEVNULL',launch)

    def test_private_identity_remains_four_fields(self):
        from monitor.v20.io.device_snapshot import DeviceIdentity
        backend=paired.Rate22Backend('serial','/tmp/relay-report');token='2'*32
        root='/home/arduino/ArduinoApps/scope-v20-dma-trial-'+token
        path='/tmp/serialmonitor-v20-recovery-'+token+'/relay.bin'
        app=root.rsplit('/',1)[-1]+'-main-1';relay='serialmonitor-usb-stream-v20-wav-'+token
        baseline=dict(identity=dict(board_serial='serial',app='old-main-1',firmware_sha256='a'*64,relay_sha256='b'*64),relay_binary='/old/relay',firmware='/old/fw',relay={})
        info={app:dict(State=dict(Running=True),Config=dict(Labels={'com.docker.compose.project.working_dir':root+'/.cache'})),relay:dict(Id='cid',State=dict(Running=True))}
        sha={path:'c'*64,'/old/relay':'b'*64,'/old/fw':'a'*64,root+'/.cache/sketch/sketch.ino.bin':'d'*64}
        with patch.object(backend,'_proof',return_value=dict(candidate_relay_sha256='c'*64)),patch.object(backend,'inspect',side_effect=info.__getitem__), \
             patch.object(backend,'sha',side_effect=sha.__getitem__),patch.object(backend,'remote',return_value=app+'\n'+relay), \
             patch('monitor.v20.memory_contract.verify_runner'),patch('monitor.v20.q_support.backend._relay_policy_equal',return_value=True):
            identity=backend.private_identity(baseline,dict(candidate_firmware_sha256='d'*64),token,'cid')
        DeviceIdentity(**identity)
        self.assertEqual(set(identity),{'board_serial','app','firmware_sha256','relay_sha256'})

    def test_bad_report_path_rejected_locally(self):
        with self.assertRaises(ValueError):paired.validate_relay('/tmp/outside/report.json',{},'serial')


if __name__=='__main__':unittest.main()

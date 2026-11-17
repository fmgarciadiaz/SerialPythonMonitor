"""Private firmware trial failure gates. All hardware/process calls are fakes."""
import copy
from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import tempfile
import types
import unittest
from unittest.mock import Mock,patch
import zipfile
from tools import trial_wav_current_v20 as trial


class SupervisorTests(unittest.TestCase):
    def run_job(self, fail=None, mismatch=False, stop=True):
        events=[];token='f'*32
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp);governor=folder/'governor';governor.write_text('powersave')
            if stop:(folder/'stop').touch()
            private_app='/home/arduino/ArduinoApps/scope-v20-dma-trial-'+token
            private_container=private_app.rsplit('/',1)[-1]+'-main-1'
            original=dict(Id='original',Image='image',Config=dict(Image='image',Env=[],Entrypoint=['/work/unoq_stream']),
                HostConfig=dict(Binds=['/old:/work/unoq_stream:ro']),State=dict(Running=True))
            oldapp=dict(Id='oldapp',State=dict(Running=True))
            newapp=dict(Id='newapp',State=dict(Running=False),Config=dict(Labels={'com.docker.compose.project.working_dir':private_app+'/.cache'}))
            candidate=copy.deepcopy(original);candidate['Id']='candidate';candidate['State']['Running']=False
            baseline=dict(relay=original,relay_binary='/old',firmware='/firmware',app_root='/same-app',app=oldapp,
                identity=dict(firmware_sha256='fw',relay_sha256='old'))
            with zipfile.ZipFile(folder/'app.zip','w') as archive:archive.writestr('app.yaml',b'name: private')
            cfg=dict(baseline=baseline,token=token,private_app=private_app,private_container=private_container,
                bsp={'/bsp':'bsp'},boot=dict(chip='gpio',reset_line=1,ready_line=2),
                governor_path=str(governor),governor='powersave',candidate_name='serialmonitor-usb-stream-v20-wav-'+token,firmware_sha256='new',
                archive_sha256=trial.digest(folder/'app.zip'),sources={'app.yaml':hashlib.sha256(b'name: private').hexdigest()})
            failures=[fail] if fail else []
            def command(args,**kwargs):
                args=list(args);events.append(args)
                if failures and failures[0]==args[:len(failures[0])]:failures.pop();raise RuntimeError('injected')
                if args[0]=='sha256sum':
                    path=args[1]
                    value={'/firmware':'fw','/old':'old','/bsp':'bsp',str(folder/'app.zip'):cfg['archive_sha256'],
                        private_app+'/.cache/sketch/sketch.ino.bin':'wrong' if mismatch else 'new'}[path]
                    return value+'  '+path
                if args[:2]==['docker','inspect']:
                    info={'original':original,'candidate':candidate,'oldapp':oldapp,private_container:newapp}[args[2]]
                    return json.dumps([info])
                if args[:2]==['docker','logs']:return 'SPI ready: first verified frame'
                if args[:2]==['docker','stop']:
                    {'original':original,'candidate':candidate}[args[-1]]['State']['Running']=False
                if args[:2]==['docker','start']:
                    {'original':original,'candidate':candidate}[args[-1]]['State']['Running']=True
                if args[:3]==['arduino-app-cli','app','stop']:
                    (newapp if args[3]==private_app else oldapp)['State']['Running']=False
                if args[:3]==['arduino-app-cli','app','start']:
                    (newapp if args[3]==private_app else oldapp)['State']['Running']=True
                if args[:2]==['docker','ps']:return private_container if newapp['State']['Running'] else ''
                if args[:2]==['docker','exec']:governor.write_text(args[-1])
                return ''
            class Docker:
                def __init__(self,*a):pass
                def request(self,*a):
                    events.append(['docker-create']);body=json.loads(a[2])
                    assert body['HostConfig']['Binds']==original['HostConfig']['Binds']
                def getresponse(self):return types.SimpleNamespace(status=201,read=lambda:b'{"Id":"candidate"}')
                def close(self):pass
            mkdir=Path.mkdir
            def safe_mkdir(p,*a,**kw):
                if str(p)==private_app:events.append(['private-mkdir']);return
                return mkdir(p,*a,**kw)
            clock=[0]
            def monotonic():clock[0]+=10;return clock[0]
            ns={}
            with patch('subprocess.check_output',side_effect=command),patch('http.client.HTTPConnection',Docker),patch('time.sleep'),patch('time.monotonic',side_effect=monotonic),patch('sys.argv',['job',str(folder),json.dumps(cfg)]),patch.object(Path,'mkdir',safe_mkdir),patch.object(zipfile.ZipFile,'extractall'):
                exec(compile(trial.JOB,'remote-wav-job','exec'),ns)
            ns['lock'].close()
            return events,json.loads((folder/'status.json').read_text())

    def test_original_relay_stops_before_app_or_reset(self):
        events,status=self.run_job()
        self.assertEqual(status['exit_status'],0)
        stop=events.index(['docker','stop','--time','3','original'])
        self.assertLess(stop,next(i for i,e in enumerate(events) if e[:3]==['arduino-app-cli','app','stop']))
        self.assertLess(stop,next(i for i,e in enumerate(events) if e[0]=='gpioset'))
        starts=[e for e in events if e[:3]==['arduino-app-cli','app','start']]
        self.assertEqual(len(starts),2)
        self.assertEqual(starts[-1][3:],['/same-app','--no-prepare'])
        self.assertEqual(status['candidate_id'],'candidate')
        self.assertTrue(status['trial_window']['stop_requested'])

    def test_private_stop_failure_prevents_restore_uploader(self):
        events,status=self.run_job(fail=['docker','stop','--time','3','candidate'])
        self.assertEqual(status['exit_status'],1)
        self.assertEqual(sum(e[:3]==['arduino-app-cli','app','start'] for e in events),1)
        self.assertIn('no uploader started',str(status['errors']))
        self.assertNotIn(['docker','start','original'],events)

    def test_wrong_cached_candidate_never_starts_private_relay(self):
        events,status=self.run_job(mismatch=True)
        self.assertEqual(status['exit_status'],1)
        self.assertNotIn(['docker-create'],events)
        self.assertIn(['arduino-app-cli','app','start','/same-app','--no-prepare'],events)
        self.assertIn(['docker','start','original'],events)

    def test_deadline_rolls_back_without_host_stop(self):
        _,status=self.run_job(stop=False)
        self.assertEqual(status['exit_status'],0)
        self.assertFalse(status['trial_window']['stop_requested'])
        self.assertGreaterEqual(status['trial_window']['held_seconds'],120)


class LocalFlowTests(unittest.TestCase):
    def test_wrong_build_never_takes_board_or_hardware(self):
        @contextmanager
        def owner(*a):self.fail('owner called');yield
        def invalid(*a):raise ValueError('wrong build')
        with tempfile.TemporaryDirectory() as tmp:
            result=trial.trial('offline','missing',Path(tmp)/'result',backend=object(),owner=owner,validate=invalid)
        self.assertFalse(result['ok']);self.assertIn('wrong build',result['error'])

    def local_flow(self, *, failed_screen=False, uncertain=False, exit_status=0, bad_governor=False, radio=False, radio_after_rf=False, radio_hold_seconds=20, private22=False, private_target=None):
        from monitor.v20.receiver.unoq_wav import State
        events=[];identity=dict(board_serial='offline',app='same',firmware_sha256='f'*64,relay_sha256='a'*64)
        class Lifecycle:
            def __init__(self,*a,**kw):pass
            @staticmethod
            def prepare_journal(*a):return 'unused'
            def capture(self):return types.SimpleNamespace(to_dict=lambda:{'exact':'snapshot'})
            def restore(self,seconds):events.append(('restore',seconds));return dict(hardware_restored=True)
        class Backend:
            def preflight(self):return dict(identity=identity,relay=dict(Id='original'))
            @contextmanager
            def receiver(self):yield types.SimpleNamespace(wav_status=types.SimpleNamespace(state=State.IDLE))
            def launch_trial(self,*a):events.append('launch');a[-1](dict(governor='powersave'))
            def ready(self,*a):return dict(candidate_id='candidate')
            def private_identity(self,*a):return identity
            def normal_rejection(self):return dict(rejected=True)
            def request_stop(self,*a):events.append('stop')
            def wait(self,*a):
                events.append('wait')
                if uncertain:raise RuntimeError('uncertain supervisor')
                return dict(state='done',exit_status=exit_status)
            def original_identity(self):return identity
            def restore_governor(self,*a):events.append('governor')
            def governor(self):return 'performance' if bad_governor else 'powersave'
            def cleanup_owned(self,*a):events.append('cleanup');return dict(stage_removed=False)
            def cleanup_job(self,*a):events.append('cleanup_job');return dict(stage_removed=True)
        @contextmanager
        def owner(*a):yield
        with tempfile.TemporaryDirectory() as tmp:
            marker=Path(tmp)/'pending'
            with patch.object(trial,'pending_path',return_value=marker),patch('monitor.v20.io.receiver_lifecycle.ReceiverLifecycle',Lifecycle),patch.object(trial,'strict_screen',side_effect=RuntimeError('reader failed') if failed_screen else None,return_value=dict(integrity_pass=True)):
                with patch.object(trial,'validate_rf_proof',return_value='rfsha'),patch.object(trial,'radio_screen',return_value=dict(integrity_pass=not failed_screen)) as radio_call:
                    result=trial.trial('offline','unused',Path(tmp)/'out',backend=Backend(),owner=owner,validate=lambda *a:dict(build_report_sha256='sha',identity_before=identity,**(dict(variant='higher-rates15',paired_relay={'validated':True}) if private_target else dict(variant='rate-22',paired_relay={'validated':True}) if private22 else {})),radio=radio,rf_proof='proof' if radio else None,radio_after_rf=radio_after_rf,radio_hold_seconds=radio_hold_seconds,
                        rf_cases=((*private_target,20),) if private_target else None,radio_target=private_target)
                    if radio_call.called:events.append(('radio_target',radio_call.call_args.kwargs))
            pending=marker.exists()
        return result,events,pending

    def test_private_multibit_radio_uses_bound_target(self):
        from tools.trial_higher_rates_v20 import profiles
        with profiles('higher-rates15'):
            result,events,pending=self.local_flow(private_target=(14,160000000//148),radio_after_rf=True)
        self.assertTrue(result['ok']);self.assertFalse(pending)
        self.assertEqual([(c['bits'],c['rate']) for c in result['cases']],[(14,40000),(14,160000000//148),(14,160000000//148)])
        kwargs=next(e[1] for e in events if isinstance(e,tuple) and e[0]=='radio_target')
        self.assertEqual((kwargs['target_bits'],kwargs['target_rate']),(14,160000000//148))

    def test_failed_screen_restores_exact_snapshot_before_cleanup(self):
        result,events,pending=self.local_flow(failed_screen=True)
        self.assertFalse(result['ok']);self.assertTrue(result['restored']);self.assertFalse(pending)
        self.assertLess(events.index('wait'),events.index(('restore',10)))
        self.assertLess(events.index(('restore',10)),events.index('cleanup'))

    def test_failed_remote_with_verified_restore_clears_marker_but_fails_trial(self):
        result,_,pending=self.local_flow(exit_status=1)
        self.assertFalse(result['ok']);self.assertTrue(result['restored']);self.assertFalse(pending)

    def test_uncertain_supervisor_preserves_pending_and_stage(self):
        result,events,pending=self.local_flow(uncertain=True)
        self.assertFalse(result['ok']);self.assertTrue(pending)
        self.assertNotIn('cleanup',events);self.assertNotIn(('restore',10),events)

    def test_governor_mismatch_preserves_pending_and_stage(self):
        result,events,pending=self.local_flow(bad_governor=True)
        self.assertFalse(result['ok']);self.assertTrue(pending);self.assertNotIn('cleanup',events)

    def test_success_requires_both_cases_and_verified_restore(self):
        result,_,pending=self.local_flow()
        self.assertTrue(result['ok']);self.assertFalse(pending);self.assertEqual(len(result['cases']),2)

    def test_radio_success_uses_one_case_and_restores(self):
        result,_,pending=self.local_flow(radio=True)
        self.assertTrue(result['ok']);self.assertFalse(pending)
        self.assertEqual(len(result['cases']),1)

    def test_combined_trial_requires_rf_then_audio_and_restore(self):
        result,_,pending=self.local_flow(radio_after_rf=True)
        self.assertTrue(result['ok']);self.assertFalse(pending)
        self.assertEqual(len(result['cases']),3)

    def test_long_combined_trial_preserves_restore_and_duration(self):
        result,_,pending=self.local_flow(radio_after_rf=True,radio_hold_seconds=120)
        self.assertTrue(result['ok']);self.assertFalse(pending)
        self.assertEqual(result['cases'][-1]['seconds'],120)

    def test_invalid_long_hold_rejected_before_backend(self):
        with self.assertRaises(ValueError):
            trial.trial('offline','unused','unused',backend=object(),radio_hold_seconds=120)

    def test_paired_rate22_uses_requested_rate_for_rf_and_audio(self):
        from tools.rate22_context_v20 import profile_context
        with profile_context():
            result,_,pending=self.local_flow(radio_after_rf=True,private22=True)
        self.assertTrue(result['ok']);self.assertFalse(pending)
        self.assertEqual([c['rate'] for c in result['cases']],[40000,2222222,2222222])

    def test_failed_rf_never_advances_combined_trial(self):
        result,_,pending=self.local_flow(radio_after_rf=True,failed_screen=True)
        self.assertFalse(result['ok']);self.assertFalse(pending)
        self.assertEqual(len(result['cases']),1)

    def test_failed_radio_still_restores_and_cleans(self):
        result,events,pending=self.local_flow(radio=True,failed_screen=True)
        self.assertFalse(result['ok']);self.assertTrue(result['restored'])
        self.assertFalse(pending);self.assertIn('cleanup',events)

    def test_missing_radio_proof_never_takes_lease(self):
        @contextmanager
        def owner(*a):self.fail('lease acquired');yield
        with tempfile.TemporaryDirectory() as tmp:
            result=trial.trial('offline','unused',Path(tmp)/'out',backend=object(),owner=owner,
                validate=lambda *a:{},radio=True)
        self.assertFalse(result['ok']);self.assertIn('RF proof',result['error'])


class CleanupTests(unittest.TestCase):
    def test_network_cleanup_refuses_busy_or_foreign_network(self):
        token='c'*32;project='scope-v20-dma-trial-'+token;network=project+'_default'
        for containers,label in [({'busy':{}},project),({},'another-project')]:
            backend=trial.WavTrialBackend('offline')
            backend.remote=Mock(side_effect=[network,json.dumps([dict(Id='network-id',Name=network,
                Containers=containers,Labels={'com.docker.compose.project':label})])])
            with self.assertRaisesRegex(RuntimeError,'ownership'):
                backend.cleanup_job(dict(token=token),'/tmp/serialmonitor-v20-recovery-'+token)
            self.assertEqual(backend.remote.call_count,2)

    def test_partial_owned_cleanup_retries_without_terminal_receipt_deletion(self):
        token='e'*32;root='/home/arduino/ArduinoApps/scope-v20-dma-trial-'+token
        folder='/tmp/serialmonitor-v20-recovery-'+token
        app_name=root.rsplit('/',1)[-1]+'-main-1';relay_name='serialmonitor-usb-stream-v20-wav-'+token
        payload=dict(token=token,private_app=root,private_container=app_name,candidate_name=relay_name)
        terminal=dict(state='done',candidate_id='relay-id',app_created=True)
        names=[app_name,relay_name];calls=[];fail=[True]
        backend=trial.WavTrialBackend('offline')
        def remote(*args):
            calls.append(args)
            if args[:4]==('docker','ps','-a','--format'):return '\n'.join(names)
            if args[:3]==('docker','ps','-a'):return ''
            if args[:2]==('docker','rm'):
                names.remove(app_name if args[2]=='app-id' else relay_name);return ''
            if args[0]=='python3':
                self.assertEqual(args[-1],root)
                if fail[0]:fail[0]=False;raise RuntimeError('host interrupted after containers removed')
                return ''
            raise AssertionError(args)
        def inspect(name):
            return dict(Id='relay-id' if name==relay_name else 'app-id',State=dict(Running=False),
                Config=dict(Labels={'com.docker.compose.project.working_dir':root+'/.cache'}))
        with patch.object(backend,'remote',side_effect=remote),patch.object(backend,'inspect',side_effect=inspect):
            with self.assertRaisesRegex(RuntimeError,'interrupted'):backend.cleanup_owned(payload,terminal,folder)
            result=backend.cleanup_owned(payload,terminal,folder)
        self.assertFalse(result['stage_removed']);self.assertEqual(names,[])
        self.assertFalse(any(c[-1]==folder for c in calls))

    def test_resume_after_cleanup_crash_keeps_terminal_until_marker_cleared(self):
        token='e'*32;identity=dict(app='original');baseline=dict(identity=identity,relay=dict(Id='old'))
        events=[];fail=[True]
        @contextmanager
        def owner(*a):yield
        class Lifecycle:
            def __init__(self,*a,**kw):pass
            def restore(self,seconds):return dict(hardware_restored=True)
        with tempfile.TemporaryDirectory() as tmp:
            marker=Path(tmp)/'pending';path=Path(tmp)/'report.json'
            payload=dict(token=token,baseline=baseline,governor='powersave')
            path.write_text(json.dumps(dict(ok=False,baseline=baseline,launch_payload=payload)))
            marker.write_text(json.dumps(dict(serial='offline',kind='wav_current_firmware',action='private_tcp_trial',
                token=token,report_path=str(path),identity=identity,relay_id='old',snapshot={})))
            class Backend:
                def request_stop(self,*a):pass
                def wait(self,*a):events.append('terminal');return dict(state='done',exit_status=1)
                def original_identity(self):return identity
                @contextmanager
                def receiver(self):yield object()
                def restore_governor(self,*a):pass
                def governor(self):return 'powersave'
                def cleanup_owned(self,*a):
                    self_assert=marker.exists();events.append(('owned_cleanup',self_assert))
                    if fail[0]:fail[0]=False;raise RuntimeError('interrupted cleanup')
                    return dict(stage_removed=False)
                def cleanup_job(self,*a):
                    events.append(('job_cleanup',marker.exists()));return dict(stage_removed=True)
            with patch.object(trial,'ROOT',Path(tmp).resolve()),patch.object(trial,'pending_path',return_value=marker),patch('monitor.v20.board_owner.board_owner',owner),patch('monitor.v20.io.receiver_lifecycle.ReceiverLifecycle',Lifecycle),patch('monitor.v20.io.device_snapshot.DeviceSnapshot.from_dict',return_value=object()):
                # Use the required report hierarchy even in this isolated fixture.
                report_dir=Path(tmp)/'diagnosticos/resultados_v20';report_dir.mkdir(parents=True)
                moved=report_dir/'report.json';path.rename(moved)
                pending=json.loads(marker.read_text());pending['report_path']=str(moved);marker.write_text(json.dumps(pending))
                first=trial.resume_pending('offline',backend=Backend())
                self.assertTrue(first['pending']);self.assertNotIn(('job_cleanup',True),events)
                second=trial.resume_pending('offline',backend=Backend())
                self.assertFalse(second['pending']);self.assertFalse(second['ok'])
                self.assertEqual(events[-1],('job_cleanup',False))
        self.assertEqual(events.count(('owned_cleanup',True)),2)


if __name__=='__main__':unittest.main()

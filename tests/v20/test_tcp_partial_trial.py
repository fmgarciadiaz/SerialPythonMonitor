"""Offline supervisor sequencing; no ADB, Docker, upload or sockets."""
import copy
from contextlib import contextmanager
import json
from pathlib import Path
import tempfile
import types
import unittest
from unittest.mock import patch

from tools import trial_tcp_partial_v20 as trial


class SupervisorTests(unittest.TestCase):
    def run_job(self, fail=None, stop=True, none_binds=False):
        events=[]
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);(root/'governor').write_text('performance')
            if stop:(root/'stop').touch()
            original=dict(Id='original',Image='image',Config=dict(Image='image',Env=[],Entrypoint=['/work/unoq_stream']),
                          HostConfig=dict(Binds=['/old:/work/unoq_stream:ro']),State=dict(Running=True))
            candidate=copy.deepcopy(original);candidate['Id']='candidate'
            candidate['HostConfig']['Binds']=['/stage/relay.bin:/work/unoq_stream:ro']
            if none_binds:
                original['HostConfig']=dict(Binds=None,Mounts=[dict(Source='/old',Target='/work/unoq_stream',ReadOnly=True)])
                candidate['HostConfig']=dict(Binds=None,Mounts=[dict(Source='/stage/relay.bin',Target='/work/unoq_stream',ReadOnly=True)])
            baseline=dict(relay=original,relay_binary='/old',firmware='/firmware',app_root='/same-app',
                          identity=dict(firmware_sha256='fw',relay_sha256='old'))
            cfg=dict(baseline=baseline,build=dict(stage='/stage',candidate_relay_sha256='new',sources={'source':'src'}),
                     bsp={'/bsp':'bsp'},boot=dict(chip='gpio',reset_line=1,ready_line=2),
                     governor_path=str(root/'governor'),governor='powersave',candidate_name='private')
            failures=[fail] if fail else []
            def command(args,**kwargs):
                args=list(args);events.append(args)
                if failures and failures[0]==args[:len(failures[0])]:
                    failures.pop();raise RuntimeError('injected')
                if args[0]=='sha256sum':return {'/firmware':'fw','/old':'old','/stage/relay.bin':'new','/stage/source':'src','/bsp':'bsp'}[args[1]]+'  '+args[1]
                if args[:2]==['docker','inspect']:
                    return json.dumps([candidate if args[2]=='candidate' else original])
                if args[:2]==['docker','logs']:return 'SPI ready: first verified frame'
                if args[:2]==['docker','exec']:(root/'governor').write_text(args[-1])
                if args[:2]==['docker','stop']:
                    (candidate if args[-1]=='candidate' else original)['State']['Running']=False
                return ''
            class Docker:
                def __init__(self,*a):pass
                def request(self,*a):events.append(['docker-create'])
                def getresponse(self):return types.SimpleNamespace(status=201,read=lambda:b'{"Id":"candidate"}')
                def close(self):pass
            elapsed=[0]
            def monotonic():elapsed[0]+=10;return elapsed[0]
            namespace={}
            with patch('subprocess.check_output',side_effect=command),patch('http.client.HTTPConnection',Docker),patch('time.sleep'),patch('time.monotonic',side_effect=monotonic),patch('sys.argv',['job',str(root),json.dumps(cfg)]):
                exec(compile(trial.JOB,'remote-job','exec'),namespace)
            namespace['lock'].close()
            return events,json.loads((root/'status.json').read_text()),(root/'governor').read_text()

    def test_stop_rolls_back_same_app_and_original_id(self):
        events,status,governor=self.run_job()
        self.assertEqual(status['exit_status'],0)
        self.assertEqual(governor,'powersave')
        self.assertEqual(sum(e[:3]==['arduino-app-cli','app','start'] for e in events),2)
        self.assertTrue(all(e[3:] == ['/same-app','--no-prepare'] for e in events if e[:3]==['arduino-app-cli','app','start']))
        self.assertLess(events.index(['docker','stop','--time','3','candidate']),events.index(['docker','start','original']))
        self.assertEqual(events[-2],['docker','start','original'])
        self.assertEqual(events[-1][:5],['docker','exec','--user','0:0','original'])

    def test_deadline_restores_without_local_stop(self):
        _,status,_=self.run_job(stop=False)
        self.assertEqual(status['exit_status'],0)

    def test_activation_failure_still_restores(self):
        events,status,_=self.run_job(fail=['arduino-app-cli','app','start'])
        self.assertEqual(status['exit_status'],1)
        self.assertEqual(events[-2],['docker','start','original'])
        self.assertEqual(events[-1][:5],['docker','exec','--user','0:0','original'])

    def test_candidate_start_failure_still_stops_then_restores(self):
        events,status,_=self.run_job(fail=['docker','start','candidate'])
        self.assertEqual(status['exit_status'],1)
        self.assertIn(['docker','stop','--time','3','candidate'],events)
        self.assertEqual(events[-2],['docker','start','original'])
        self.assertEqual(events[-1][:5],['docker','exec','--user','0:0','original'])

    def test_none_binds_mounts_policy(self):
        _,status,_=self.run_job(none_binds=True)
        self.assertEqual(status['exit_status'],0)

    def test_stop_candidate_failure_prevents_another_upload(self):
        events,status,_=self.run_job(fail=['docker','stop','--time','3','candidate'])
        self.assertEqual(status['exit_status'],1)
        self.assertEqual(sum(e[:3]==['arduino-app-cli','app','start'] for e in events),1)
        self.assertNotIn(['docker','start','original'],events)
        self.assertIn('no uploader started',str(status['errors']))

    def test_firmware_mismatch_never_mutates(self):
        events,status,_=self.run_job(fail=['sha256sum','/firmware'])
        self.assertEqual(status['exit_status'],1)
        self.assertFalse(any(e[:2]==['docker','stop'] for e in events))


class LocalTests(unittest.TestCase):
    def test_invalid_build_precedes_owner_and_hardware(self):
        backend=types.SimpleNamespace(preflight=lambda:self.fail('hardware called'))
        @contextmanager
        def owner(*args):
            self.fail('board lock called before local validation')
            yield
        def invalid(*args):raise ValueError('bad build')
        with tempfile.TemporaryDirectory() as tmp:
            result=trial.trial('offline-test',Path(tmp)/'missing',Path(tmp)/'result',
                               backend=backend,owner=owner,validate=invalid)
        self.assertFalse(result['ok']);self.assertIn('bad build',result['error'])

    def local_flow(self, *, screen_failure=True, exit_status=0, governor_equal=True, radio=False):
        from monitor.v20.receiver.unoq_wav import State
        events=[]
        identity=dict(board_serial='offline',app='same',firmware_sha256='f'*64,relay_sha256='a'*64)
        class Lifecycle:
            def __init__(self,*a,**k):pass
            @staticmethod
            def prepare_journal(*a):return 'unused'
            def capture(self):
                events.append('capture');return types.SimpleNamespace(to_dict=lambda:{'original':True})
            def restore(self,*a):events.append('snapshot_restore');return dict(hardware_restored=True)
        class Backend:
            def preflight(self):return dict(identity=identity,relay=dict(Id='original'))
            @contextmanager
            def receiver(self):yield types.SimpleNamespace(wav_status=types.SimpleNamespace(state=State.IDLE))
            def launch_trial(self,*a):events.append('launch');a[-1](dict(governor='powersave'))
            def restore_governor(self,*a):events.append('governor_restore')
            def governor(self):return 'powersave' if governor_equal else 'performance'
            def ready(self,*a):return dict(candidate_id='private')
            def private_identity(self,*a):return identity
            def normal_rejection(self):return dict(rejected=True,relay_missing='expected')
            def request_stop(self,*a):events.append('stop')
            def wait(self,*a):events.append('wait');return dict(state='done',exit_status=exit_status)
            def original_identity(self):events.append('original_identity');return identity
        @contextmanager
        def owner(*a):yield
        with tempfile.TemporaryDirectory() as tmp:
            marker=Path(tmp)/'pending.json'
            with patch.object(trial,'pending_path',return_value=marker),patch('monitor.v20.io.receiver_lifecycle.ReceiverLifecycle',Lifecycle),patch.object(trial,'strict_screen',side_effect=RuntimeError('reader failed') if screen_failure else None,return_value=dict(integrity_pass=True)),patch.object(trial,'radio_screen',side_effect=RuntimeError('GUI failed') if screen_failure else None,return_value=dict(integrity_pass=True)):
                result=trial.trial('offline','unused',Path(tmp)/'out',backend=Backend(),owner=owner,
                    validate=lambda *a:dict(build_report_sha256='build',identity_before=identity),radio=radio)
            pending=marker.exists()
        return result,events,pending

    def test_radio_failure_waits_restores_and_clears_verified_pending(self):
        result,events,pending=self.local_flow(radio=True)
        self.assertFalse(result['ok']);self.assertFalse(pending);self.assertTrue(result['restored'])
        self.assertLess(events.index('wait'),events.index('snapshot_restore'))

    def test_radio_success_requires_one_completed_case(self):
        result,_,pending=self.local_flow(radio=True,screen_failure=False)
        self.assertTrue(result['ok']);self.assertFalse(pending)
        self.assertEqual(len(result['cases']),1)
        self.assertEqual(result['cases'][0]['a0_rate'],40000)

    def test_radio_result_rejects_empty_and_incomplete_evidence(self):
        self.assertFalse(trial.radio_result({}, {}, 0)['integrity_pass'])
        gui=dict(assertions=dict.fromkeys(trial.RADIO_ASSERTIONS,True),errors=[],
                 radio_hold_seconds=20,radio_played_samples=800000)
        wire=dict(native_counters_expected=True,epoch_count=1,
                  radio_playing=dict(frames=1,samples=100,send_nodes=1))
        self.assertTrue(trial.radio_result(gui,wire,0)['integrity_pass'])
        self.assertEqual(trial.radio_result(gui,wire,0,queue_capacity=4)['private_reserve']['capacity'],4)
        for missing in trial.RADIO_ASSERTIONS:
            bad=copy.deepcopy(gui);bad['assertions'].pop(missing)
            self.assertFalse(trial.radio_result(bad,wire,0)['integrity_pass'])
        for key,value in [('errors',['worker error']),('radio_hold_seconds',19.9),('radio_played_samples',0)]:
            self.assertFalse(trial.radio_result(dict(gui,**{key:value}),wire,0)['integrity_pass'])
        self.assertFalse(trial.radio_result(gui,dict(wire,radio_playing={}),0)['integrity_pass'])
        self.assertFalse(trial.radio_result(gui,wire,1)['integrity_pass'])

    def test_reader_failure_waits_restores_and_clears_verified_pending(self):
        result,events,pending=self.local_flow()
        self.assertFalse(pending)
        self.assertFalse(result['ok']);self.assertTrue(result['restored'])
        self.assertLess(events.index('stop'),events.index('wait'))
        self.assertLess(events.index('wait'),events.index('snapshot_restore'))

    def test_terminal_failure_can_restore_without_claiming_trial_pass(self):
        result,_,pending=self.local_flow(screen_failure=False,exit_status=1)
        self.assertFalse(pending);self.assertTrue(result['restored']);self.assertFalse(result['ok'])

    def test_terminal_success_and_cases_required_for_pass(self):
        result,_,pending=self.local_flow(screen_failure=False)
        self.assertFalse(pending);self.assertTrue(result['ok'])

    def test_backend_terminal_failure_receipt_returned_for_verification(self):
        backend=trial.TrialBackend('offline')
        with patch.object(trial.RecoveryBackend,'wait',side_effect=trial.RemoteJobFailed('failed')),patch.object(backend,'remote',return_value=json.dumps(dict(state='done',exit_status=1))):
            self.assertEqual(backend.wait('folder')['exit_status'],1)

    def test_normal_rejection_requires_exact_missing_relay_error(self):
        backend=trial.TrialBackend('offline')
        pending=RuntimeError('Restablecimiento Q pendiente; usar Restablecer Q para reconciliarlo antes de Conectar.')
        relay=RuntimeError('V20 requiere Scope V20 y su relay ya activos; usar Restablecer Q con la adquisición desconectada.')
        with patch('monitor.v20.io.live_connection.installed_identity',side_effect=[pending,relay]):
            self.assertTrue(backend.normal_rejection()['rejected'])
        with patch('monitor.v20.io.live_connection.installed_identity',side_effect=[pending,RuntimeError('cloud timeout')]):
            with self.assertRaisesRegex(RuntimeError,'cloud timeout'):backend.normal_rejection()

    def test_signal_handlers_restored_after_failure_cleanup(self):
        import signal
        before={sig:signal.getsignal(sig) for sig in (signal.SIGINT,signal.SIGTERM)}
        self.local_flow()
        self.assertEqual(before,{sig:signal.getsignal(sig) for sig in before})

    def test_real_14_40k_configuration_has_no_native_queue_metadata(self):
        from monitor.v20.receiver.unoq_acquisition import Configuration
        config=Configuration(14,40000)
        self.assertIsNone(config._native)
        decoder=types.SimpleNamespace(pairs=0,status=dict(dropped=0,fatal=0))
        def pump():decoder.pairs+=40000
        receiver=types.SimpleNamespace(config=config,config_applied=types.SimpleNamespace(request_id=1,epoch=1),
            configure=lambda c:None,connection=types.SimpleNamespace(read=lambda:b''),decoder=decoder,pump=pump)
        elapsed=[0]
        def clock():elapsed[0]+=.25;return elapsed[0]
        metrics=types.SimpleNamespace(feed=lambda data:None,report=lambda:dict(all={}))
        with patch('tools.relay_wire_metrics_v19.WireMetrics',return_value=metrics),patch('tools.private_v20_pair.reserve_screen',return_value={}):
            result=trial.strict_screen(receiver,config,1,monotonic=clock)
        self.assertEqual(result['queue_capacity'],4);self.assertTrue(result['integrity_pass'])

    def test_governor_mismatch_preserves_pending_after_sample_restoration(self):
        result,events,pending=self.local_flow(screen_failure=False,governor_equal=False)
        self.assertTrue(pending);self.assertFalse(result['ok']);self.assertFalse(result.get('restored',False))
        self.assertEqual(result['launch_payload']['governor'],'powersave')
        self.assertLess(events.index('snapshot_restore'),events.index('governor_restore'))

    def test_insufficient_sample_amount_rejected(self):
        config=types.SimpleNamespace(actual_rate=40000,bits=14,rate=40000,period=32,node_pairs=448,channels=2)
        receiver=types.SimpleNamespace(config=config,config_applied=True,
            configure=lambda c:None,connection=types.SimpleNamespace(read=lambda:b''),
            decoder=types.SimpleNamespace(pairs=0),pump=lambda:None)
        elapsed=[0]
        def clock():elapsed[0]+=1;return elapsed[0]
        with self.assertRaisesRegex(RuntimeError,'quantity'):
            trial.strict_screen(receiver,config,10,monotonic=clock)

if __name__=='__main__':unittest.main()

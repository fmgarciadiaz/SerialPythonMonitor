from contextlib import contextmanager
import json
from pathlib import Path
import shlex
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock,patch
from monitor.v20.q_support import working_pair as pair
from monitor.v20.io.live_connection import installed_identity
from tools.activate_working_v20 import execute_working


class WorkflowTests(unittest.TestCase):
    def setup_case(self):
        baseline=dict(identity=dict(firmware_sha256='a'*64,relay_sha256='b'*64),
                      app_sources={'source':'c'*64},**{k:True for k in
                      ('generator_off','wav_idle','receiver_closed','identity_verified','source_manifest_verified')})
        backend=Mock();backend._board.return_value=SimpleNamespace(serial='board')
        backend.owner.return_value.__enter__=Mock();backend.owner.return_value.__exit__=Mock()
        backend.preflight.return_value={k:True for k in
            ('production_backend_qualified','rollback_rehearsal_verified','cached_launcher_verified')}
        backend.capture.return_value=baseline
        backend.backup.return_value={k:True for k in ('export_verified','source_archive_verified','full_cache_verified',
            'firmware_elf_bin_verified','relay_verified','paired_manifest_persisted')}
        candidate=dict(firmware_sha256='d'*64,relay_sha256='e'*64)
        backend._identity.return_value=dict(board_serial='board',app=pair.APP,**candidate)
        return backend,dict(candidate_identity=baseline['identity']),candidate,{k:True for k in pair.CHECKS}

    def test_verified_success_keeps_v20_running_and_publishes_only_after_saved_binding(self):
        backend,acceptance,candidate,verification=self.setup_case();report={};saves=[]
        publish=Mock(side_effect=lambda:self.assertTrue(saves[-1]['ok']))
        with patch('tools.activate_working_v20.rollback_once') as rollback:
            self.assertTrue(execute_working(backend,acceptance,candidate,report,
                lambda:saves.append(dict(report)),publish,activate_pair=Mock(return_value=verification)))
        rollback.assert_not_called();publish.assert_called_once()
        self.assertNotIn('restoration',report);self.assertTrue(report['private_firmware_activated'])
        self.assertEqual(report['source_changes'],dict(remove=[],added=[],replace=[]))
        self.assertFalse(report['promoted']);backend.owner.assert_called_once()

    def test_each_false_verification_and_cancellation_roll_back_before_publish(self):
        variants=[dict({k:True for k in pair.CHECKS},**{name:False}) for name in pair.CHECKS]+[KeyboardInterrupt()]
        for result in variants:
            with self.subTest(result=result):
                backend,acceptance,candidate,_=self.setup_case();report={};publish=Mock()
                activation=Mock(side_effect=result) if isinstance(result,BaseException) else Mock(return_value=result)
                with patch('tools.activate_working_v20.rollback_once',return_value=dict(ok=True)) as rollback:
                    self.assertFalse(execute_working(backend,acceptance,candidate,report,lambda:None,publish,activation))
                rollback.assert_called_once();publish.assert_not_called()
                self.assertTrue(report['restoration']['ok']);self.assertFalse(report['private_firmware_activated'])

    def test_preflight_failure_is_read_only_and_publish_failure_restores_v19(self):
        backend,acceptance,candidate,verification=self.setup_case();backend.preflight.side_effect=RuntimeError('busy')
        with patch('tools.activate_working_v20.rollback_once') as rollback:
            self.assertFalse(execute_working(backend,acceptance,candidate,{},lambda:None,Mock()))
        backend.quiesce.assert_not_called();rollback.assert_not_called()
        backend,acceptance,candidate,verification=self.setup_case()
        with patch('tools.activate_working_v20.rollback_once',return_value=dict(ok=True)) as rollback:
            self.assertFalse(execute_working(backend,acceptance,candidate,{},lambda:None,
                Mock(side_effect=OSError('receipt write failed')),Mock(return_value=verification)))
        rollback.assert_called_once()


class WorkingReceiptTests(unittest.TestCase):
    @contextmanager
    def fixture(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp).resolve();proof_path=root/pair.PROOF;proof_path.parent.mkdir(parents=True)
            for folder in ('oscilloscope','relay'):
                path=root/'arduino/v20'/folder;path.mkdir(parents=True);(path/'source').write_text(folder)
            (proof_path.parent/'relay.bin').write_bytes(b'relay')
            identity=dict(board_serial='board',app=pair.APP,firmware_sha256='a'*64,
                          relay_sha256=pair.digest(proof_path.parent/'relay.bin'))
            contract={'pinned':'bsp'}
            proof=dict(private=True,promoted=False,version=20,ok=True,restoration=dict(ok=True),
                       cases=[dict(state='complete',metrics=dict(integrity_pass=True))]*2,
                       baseline=dict(identity=dict(board_serial='board')),memory_contract=contract,
                       firmware_before=identity['firmware_sha256'],relay_sha256=identity['relay_sha256'],
                       v20_sources=pair.manifest(root/'arduino/v20/oscilloscope'),
                       relay_sources=pair.manifest(root/'arduino/v20/relay'))
            proof_path.write_text(json.dumps(proof))
            report_path=root/'diagnosticos/resultados_v20/activation/report.json';report_path.parent.mkdir()
            report=dict(private=True,promoted=False,ok=True,private_firmware_activated=True,private_identity=identity,
                        private_verification={k:True for k in pair.CHECKS},source_report=str(proof_path),
                        source_report_sha256=pair.digest(proof_path),memory_contract=contract,v20_sources=proof['v20_sources'])
            report_path.write_text(json.dumps(report));receipt_path=root/'working_pair.json'
            with patch.object(pair,'ROOT',root),patch.object(pair,'RECEIPT',receipt_path),patch.object(pair,'load_contract',return_value=contract),patch.object(pair,'verify_runner') as bsp:
                receipt=pair.receipt_from_report(report_path,'board');receipt_path.write_text(json.dumps(receipt))
                yield root,proof_path,report_path,receipt_path,receipt,identity,bsp

    def test_exact_receipt_and_bsp_with_no_deployment(self):
        with self.fixture() as (_,_,_,_,_,identity,bsp):
            commands=[]
            def runner(*args):
                command=shlex.split(args[-1]);commands.append(command)
                if command[:2]==['docker','ps']:return pair.APP+'\nserialmonitor-usb-stream-v20\n'
                if command[:2]==['docker','inspect']:
                    return json.dumps([dict(Config=dict(Labels={'com.docker.compose.project.working_dir':
                        '/home/arduino/ArduinoApps/'+pair.APP.removesuffix('-main-1')+'/.cache'}))] if command[-1]==pair.APP
                        else [dict(Mounts=[dict(Source='/home/arduino/.cache/serialmonitor/working/unoq_stream',Destination='/work/unoq_stream')])])
                if command[0]=='sha256sum':
                    key='firmware_sha256' if command[-1].endswith('.bin') else 'relay_sha256'
                    return identity[key]+'  '+command[-1]
                raise AssertionError(command)
            self.assertEqual(installed_identity('board',runner),identity)
            bsp.assert_called_once_with('board',runner)
            self.assertTrue(all(command[0]=='sha256sum' or command[:2] in (['docker','ps'],['docker','inspect']) for command in commands))

    def test_receipt_tampering_board_app_hash_and_contract_are_rejected(self):
        with self.fixture() as (_,_,_,path,receipt,identity,bsp):
            for changed in (dict(identity=dict(identity,board_serial='other')),dict(identity=dict(identity,app='scope-other-main-1')),
                            dict(identity=dict(identity,firmware_sha256='b'*64)),dict(promoted=True),
                            dict(source_report_sha256='0'*64),dict(memory_contract={})):
                path.write_text(json.dumps(dict(receipt,**changed)))
                with self.subTest(changed=changed),self.assertRaises(RuntimeError):pair.working_identity('board',Mock())
            bsp.assert_not_called()

    def test_changed_sources_proof_binary_and_activation_are_rejected(self):
        with self.fixture() as (root,proof,report,_,_,_,bsp):
            for path in (root/'arduino/v20/oscilloscope/source',root/'arduino/v20/relay/source',proof,
                         proof.parent/'relay.bin',report):
                original=path.read_bytes();path.write_bytes(original+b' ')
                with self.subTest(path=path),self.assertRaises(RuntimeError):pair.working_identity('board',Mock())
                path.write_bytes(original)
            bsp.assert_not_called()

    def test_firmware_update_binds_build_trial_sources_and_binary(self):
        with self.fixture() as (root,proof_path,report_path,receipt_path,receipt,identity,bsp):
            folder=root/'arduino/v20/oscilloscope';(folder/'source').unlink()
            (folder/'sketch').mkdir();(folder/'sketch/benchmark_protocol.h').write_text('old')
            for name in ('sketch.ino','native_profiles.h','high_rate_profile.h','sample_packing.h'):
                (folder/'sketch'/name).write_text('base '+name)
            relay=root/'arduino/v20/relay'
            for name in ('native_profiles.h','high_rate_profile.h'):(relay/name).write_text('base '+name)
            baseline=pair.manifest(folder);proof=json.loads(proof_path.read_text());proof['v20_sources']=baseline
            proof['relay_sources']=pair.manifest(relay)
            proof_path.write_text(json.dumps(proof))
            (folder/'sketch/benchmark_protocol.h').write_text('new')
            candidate={p.name:pair.digest(p) for p in (folder/'sketch').iterdir()}
            build_path=root/'diagnosticos/resultados_v20/build/report.json';build_path.parent.mkdir()
            binary=build_path.parent/'sketch.ino.bin';binary.write_bytes(b'candidate')
            new_identity=dict(identity,firmware_sha256=pair.digest(binary))
            build=dict(version=20,private=True,promoted=False,deploys=False,ok=True,variant='chunk-copy',stage_removed=True,
                baseline_sources=baseline,candidate_sources=candidate,identity_before=identity,identity_after=identity,
                candidate_firmware_sha256=new_identity['firmware_sha256'],remote_status=dict(state='complete',exit_code=0,
                control=dict(matches_installed=True,sha256=identity['firmware_sha256']),
                artifacts={'sketch.ino.bin':dict(sha256=new_identity['firmware_sha256'])}))
            build_path.write_text(json.dumps(build))
            trial_path=root/'diagnosticos/resultados_v20/trial/report.json';trial_path.parent.mkdir()
            trial=dict(version=20,private=True,promoted=False,ok=True,restored=True,pending=False,
                restoration=dict(hardware_restored=True),build_report_sha256=pair.digest(build_path),baseline=dict(identity=identity),
                private_identity=dict(new_identity,app='trial'),launch_payload=dict(firmware_sha256=new_identity['firmware_sha256'],
                sources={'sketch/'+k:v for k,v in candidate.items()}),cases=[dict(bits=8,rate=2000000,metrics=dict(integrity_pass=True)),
                dict(scenario='native_gui_radio_a0_after_rf',seconds=120,metrics=dict(integrity_pass=True,gui=dict(radio_hold_seconds=120)))])
            trial_path.write_text(json.dumps(trial))
            update=dict(build_report=str(build_path),build_report_sha256=pair.digest(build_path),trial_report=str(trial_path),
                trial_report_sha256=pair.digest(trial_path),baseline_sources=baseline,baseline_firmware_sha256=identity['firmware_sha256'])
            report=json.loads(report_path.read_text());report.update(private_identity=new_identity,v20_sources=pair.manifest(folder),
                source_report_sha256=pair.digest(proof_path),firmware_update=update)
            report_path.write_text(json.dumps(report))
            updated=pair.receipt_from_report(report_path,'board');receipt_path.write_text(json.dumps(updated))
            self.assertEqual(pair.working_identity('board',Mock()),new_identity)
            # Preserve the PCM receipt and validate a second update against it,
            # even though the live source tree now contains the ping candidate.
            parent_path=root/'respaldos/parejas/pcm/working_pair.json';parent_path.parent.mkdir(parents=True)
            parent_path.write_text(json.dumps(updated))
            ping_build_path=root/'diagnosticos/resultados_v20/ping_build/report.json';ping_build_path.parent.mkdir()
            ping_binary=ping_build_path.parent/'sketch.ino.bin';ping_binary.write_bytes(b'ping')
            ping_identity=dict(new_identity,firmware_sha256=pair.digest(ping_binary))
            ping_candidate=dict(candidate)
            ping_candidate['benchmark_protocol.h']='e'*64
            ping_candidate['ping_words.h']='f'*64
            ping_build=dict(build,variant='ping-words',baseline_sources=updated['v20_sources'],
                candidate_sources=ping_candidate,identity_before=new_identity,identity_after=new_identity,
                candidate_firmware_sha256=ping_identity['firmware_sha256'],receipt_sha256=pair.digest(parent_path),
                remote_status=dict(state='complete',exit_code=0,control=dict(matches_installed=True,sha256=new_identity['firmware_sha256']),
                artifacts={'sketch.ino.bin':dict(sha256=ping_identity['firmware_sha256'])}))
            ping_build_path.write_text(json.dumps(ping_build))
            ping_trial_path=root/'diagnosticos/resultados_v20/ping_trial/report.json';ping_trial_path.parent.mkdir()
            ping_trial=dict(trial,build_report_sha256=pair.digest(ping_build_path),baseline=dict(identity=new_identity),
                private_identity=ping_identity,launch_payload=dict(firmware_sha256=ping_identity['firmware_sha256'],
                sources={'sketch/'+k:v for k,v in ping_candidate.items()}))
            ping_trial_path.write_text(json.dumps(ping_trial))
            ping_update=dict(build_report=str(ping_build_path),build_report_sha256=pair.digest(ping_build_path),
                trial_report=str(ping_trial_path),trial_report_sha256=pair.digest(ping_trial_path),
                baseline_sources=updated['v20_sources'],baseline_firmware_sha256=new_identity['firmware_sha256'],
                parent_receipt=dict(path=str(parent_path),sha256=pair.digest(parent_path)))
            expected=dict(updated['v20_sources'],**{'sketch/benchmark_protocol.h':'e'*64,'sketch/ping_words.h':'f'*64})
            self.assertEqual(pair.checked_update(ping_update,proof,ping_identity,receipt=updated),expected)
            ping_report_path=root/'diagnosticos/resultados_v20/ping_activation/report.json';ping_report_path.parent.mkdir()
            ping_report=dict(report,private_identity=ping_identity,v20_sources=expected,firmware_update=ping_update)
            ping_report_path.write_text(json.dumps(ping_report))
            ping_receipt=pair._receipt_from_report(ping_report_path)
            ping_parent=root/'respaldos/parejas/ping/working_pair.json';ping_parent.parent.mkdir()
            ping_parent.write_text(json.dumps(ping_receipt))
            rate_dir=root/'diagnosticos/resultados_v20/rate_build';rate_dir.mkdir()
            rate_binary=rate_dir/'sketch.ino.bin';rate_binary.write_bytes(b'rate')
            relay_dir=root/'diagnosticos/resultados_v20/relay_build';relay_dir.mkdir()
            relay_binary=relay_dir/'relay.bin';relay_binary.write_bytes(b'rate relay')
            rate_identity=dict(ping_identity,firmware_sha256=pair.digest(rate_binary),relay_sha256=pair.digest(relay_binary))
            rate_candidate=dict(ping_candidate)
            for name in ('sketch.ino','native_profiles.h','high_rate_profile.h','sample_packing.h','frame_copy.h','pack8.h'):
                rate_candidate[name]=pair.digest(rate_binary) if name not in ('native_profiles.h','high_rate_profile.h') else 'a'*64
            rate_build=dict(ping_build,variant='rate-22',baseline_sources=expected,candidate_sources=rate_candidate,
                identity_before=ping_identity,identity_after=ping_identity,candidate_firmware_sha256=rate_identity['firmware_sha256'],
                receipt_sha256=pair.digest(ping_parent),remote_status=dict(state='complete',exit_code=0,
                control=dict(matches_installed=True,sha256=ping_identity['firmware_sha256']),
                artifacts={'sketch.ino.bin':dict(sha256=rate_identity['firmware_sha256'])}))
            rate_path=rate_dir/'report.json';rate_path.write_text(json.dumps(rate_build))
            relay_before=proof['relay_sources'];relay_after=dict(relay_before)
            for name in ('native_profiles.h','high_rate_profile.h'):relay_after[name]='a'*64
            relay_report=dict(version=20,private=True,promoted=False,deploys=False,ok=True,stage_removed=True,
                identity_before=ping_identity,identity_after=ping_identity,receipt_sha256=pair.digest(ping_parent),
                firmware_build_report_sha256=pair.digest(rate_path),candidate_firmware_sha256=rate_identity['firmware_sha256'],
                baseline_relay_sources=relay_before,candidate_relay_sources=relay_after,candidate_relay_sha256=rate_identity['relay_sha256'],
                remote_status=dict(state='complete',ok=True,control=dict(exit_code=0,sha256=ping_identity['relay_sha256']),
                    candidate=dict(exit_code=0,sha256=rate_identity['relay_sha256'])))
            relay_path=relay_dir/'report.json';relay_path.write_text(json.dumps(relay_report))
            rate_trial_dir=root/'diagnosticos/resultados_v20/rate_trial';rate_trial_dir.mkdir()
            rate_trial=dict(trial,build_report_sha256=pair.digest(rate_path),baseline=dict(identity=ping_identity),
                private_identity=rate_identity,launch_payload=dict(firmware_sha256=rate_identity['firmware_sha256'],
                    paired_relay_sha256=rate_identity['relay_sha256'],relay_report_sha256=pair.digest(relay_path),
                    sources={'sketch/'+k:v for k,v in rate_candidate.items()}),
                cases=[dict(bits=8,rate=2222222,metrics=dict(integrity_pass=True)),
                    dict(scenario='native_gui_radio_a0_after_rf',bits=8,rate=2222222,seconds=120,metrics=dict(integrity_pass=True,gui=dict(radio_hold_seconds=120)))])
            rate_trial_path=rate_trial_dir/'report.json';rate_trial_path.write_text(json.dumps(rate_trial))
            rate_update=dict(build_report=str(rate_path),build_report_sha256=pair.digest(rate_path),
                trial_report=str(rate_trial_path),trial_report_sha256=pair.digest(rate_trial_path),
                baseline_sources=expected,baseline_firmware_sha256=ping_identity['firmware_sha256'],
                parent_receipt=dict(path=str(ping_parent),sha256=pair.digest(ping_parent)),
                relay_build_report=str(relay_path),relay_build_report_sha256=pair.digest(relay_path))
            rate_receipt=dict(ping_receipt,identity=rate_identity,relay_sources=relay_after)
            rate_sources={'sketch/'+k:v for k,v in rate_candidate.items()}
            self.assertEqual(pair.checked_update(rate_update,proof,rate_identity,receipt=rate_receipt),rate_sources)
            for key,value in [('receipt_sha256','0'*64),('candidate_relay_sha256','0'*64),
                              ('baseline_relay_sources',{}),('firmware_build_report_sha256','0'*64)]:
                relay_path.write_text(json.dumps(dict(relay_report,**{key:value})))
                modified=dict(rate_update,relay_build_report_sha256=pair.digest(relay_path))
                with self.subTest(key=key),self.assertRaises(RuntimeError):
                    pair.checked_update(modified,proof,rate_identity,receipt=rate_receipt)
            relay_path.write_text(json.dumps(relay_report))
            for change in (dict(restored=False),dict(pending=True),
                           dict(launch_payload=dict(rate_trial['launch_payload'],paired_relay_sha256='0'*64)),
                           dict(cases=[dict(bits=8,rate=2222222,metrics=dict(integrity_pass=True))])):
                rate_trial_path.write_text(json.dumps(dict(rate_trial,**change)))
                revised=dict(rate_update,trial_report_sha256=pair.digest(rate_trial_path))
                with self.subTest(change=change),self.assertRaises(RuntimeError):
                    pair.checked_update(revised,proof,rate_identity,receipt=rate_receipt)
            rate_trial_path.write_text(json.dumps(rate_trial))
            relay_binary.write_bytes(b'tamper')
            with self.assertRaises(RuntimeError):pair.checked_update(rate_update,proof,rate_identity,receipt=rate_receipt)
            bad_build=dict(ping_build,candidate_sources=dict(ping_candidate,extra='a'*64))
            ping_build_path.write_text(json.dumps(bad_build))
            bad_update=dict(ping_update,build_report_sha256=pair.digest(ping_build_path))
            with self.assertRaises(RuntimeError):pair.checked_update(bad_update,proof,ping_identity,receipt=updated)
            ping_build_path.write_text(json.dumps(ping_build))
            parent_path.write_text(parent_path.read_text()+' ')
            with self.assertRaises(RuntimeError):pair.checked_update(ping_update,proof,ping_identity,receipt=updated)
            for name,value in [('pending',True),('restored',False),('build_report_sha256','0'*64)]:
                altered=dict(trial,**{name:value});trial_path.write_text(json.dumps(altered))
                revised=dict(update,trial_report_sha256=pair.digest(trial_path))
                with self.subTest(name=name),self.assertRaises(RuntimeError):pair.checked_local(dict(updated,firmware_update=revised),'board')
            trial_path.write_text(json.dumps(trial))
            binary.write_bytes(b'tampered')
            with self.assertRaises(RuntimeError):pair.checked_local(updated,'board')

    def test_explicit_private_identity_does_not_consume_working_receipt(self):
        with patch.object(pair,'working_identity',side_effect=AssertionError('must not use receipt')):
            with self.assertRaises(RuntimeError):installed_identity('board',lambda *args:'',expected_app=pair.APP,require_accepted=False)

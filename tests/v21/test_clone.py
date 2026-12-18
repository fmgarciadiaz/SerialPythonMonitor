import hashlib
import json
import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from unittest.mock import Mock, patch

ROOT=Path(__file__).resolve().parents[2]

class V21CloneTest(unittest.TestCase):
    def test_firmware_and_relay_sources_match_v20(self):
        v21_evolved = {'sketch.ino', 'sketch.yaml', 'acquisition.h', 'acquisition_storage.h', 'high_rate_profile.h', 'native_profiles.h', 'wav.h', 'wav_queue.h', 'wav_dma.h', 'wav_protocol.h', 'generator.h', 'generator_dma.h', 'config_relay_protocol.h', 'unoq_config_stream.c', 'cpu_profile.h', 'transport_policy.h'}
        for folder in ('oscilloscope/sketch','relay'):
            a=ROOT/'arduino/v20'/folder
            b=ROOT/'arduino/v21'/folder
            for p in a.rglob('*'):
                if p.is_file() and p.suffix != '.pyc' and '__pycache__' not in p.parts:
                    rel = p.relative_to(a)
                    if rel.name in v21_evolved:
                        continue
                    with self.subTest(path=str(rel)):
                        self.assertEqual(p.read_bytes(),(b/rel).read_bytes())

    def test_manifest_source_hashes(self):
        root=ROOT/'arduino/v21'
        manifest=json.loads((root/'manifest.json').read_text())
        self.assertEqual(manifest['version'],21)
        self.assertEqual(manifest['hardware_acceptance'],'experimental-integrated')
        for path,digest in manifest['files_sha256'].items():
            self.assertEqual(hashlib.sha256((root/path).read_bytes()).hexdigest(),digest,path)

    def test_installed_identity_receipt_is_v21(self):
        from monitor.v21.io.live_connection import accepted_identity
        value=accepted_identity()
        self.assertEqual(len(value['firmware_sha256']),64)
        self.assertEqual(len(value['relay_sha256']),64)

    def test_dual_maxima_are_selectable_with_matching_queue_geometry(self):
        from monitor.v21.receiver.rate_catalog import catalog_rates
        from monitor.v21.receiver.unoq_acquisition import Configuration

        cases = ((8, 800000, 200, 3888, 16), (10, 640000, 250, 4176, 16),
                 (12, 540540, 296, 4032, 16), (14, 434782, 368, 3968, 16),
                 (16, 76226, 2099, 3456, 4))
        firmware = (ROOT/'arduino/v21/oscilloscope/sketch/native_profiles.h').read_bytes()
        self.assertEqual(firmware, (ROOT/'arduino/v21/relay/native_profiles.h').read_bytes())
        for bits, rate, ticks, pairs, slots in cases:
            with self.subTest(bits=bits):
                self.assertIn(rate, catalog_rates(bits))
                config = Configuration(bits, rate)
                self.assertEqual((config.channels, config.period, config.node_pairs), (2, ticks, pairs))
                self.assertEqual(config._native['queue_slots'], slots)
                self.assertIn(f'{{{bits}, 2, {ticks}, {pairs}}}'.encode(), firmware)

    def test_distributed_zip_matches_v21(self):
        from monitor.v21.q_support.initial_package import package_payload
        from monitor.v21.memory_contract import load_contract

        contract, _, sources, _ = package_payload(ROOT / 'scope-v21-install.zip')
        self.assertIn(b'arduino:zephyr (1.1.0)', sources['sketch/sketch.yaml'])
        self.assertEqual(contract['memory_contract'], load_contract())

    def test_bsp_contract_checks_exact_files_and_hashes(self):
        from monitor.v21.memory_contract import load_contract, verify_output

        contract = load_contract()
        self.assertLess(contract['kernel_image_end'], contract['begin'])
        self.assertLess(contract['storage_end'], contract['end'])
        rows = [f'{digest}  {name}' for name, digest in contract['bsp_files'].items()]
        self.assertEqual(verify_output('\n'.join(rows), contract), contract['bsp_files'])
        with self.assertRaises(RuntimeError):
            verify_output('\n'.join(rows[1:]), contract)
        with self.assertRaises(RuntimeError):
            verify_output('\n'.join(['0' * 64 + rows[0][64:], *rows[1:]]), contract)

    def test_prepare_routes_installed_partial_and_initial_q(self):
        from monitor.v21.q_support import service

        unrelated = {'name': 'Mi proyecto App Lab'}
        scope = {'name': 'Scope V21'}
        for apps, containers, directory, state in (
                ([unrelated], 'otro', False, 'initial'),
                ([unrelated, scope], 'otro', True, 'partial'),
                ([unrelated, scope], 'scope-v21-main-1\nserialmonitor-usb-stream-v21', True, 'installed')):
            with self.subTest(state=state), TemporaryDirectory() as folder:
                report = Path(folder)/'report.json'
                backend = Mock()
                backend.remote.side_effect = [json.dumps({'apps': apps}), containers, json.dumps(directory)]
                with patch.object(service, 'recover', return_value={'ok': True}) as recovery, \
                        patch.object(service, 'install_pending_path', return_value=Path(folder)/'install'), \
                        patch.object(service, 'pending_path', return_value=Path(folder)/'recovery'):
                    result = service.prepare('board', report, backend=backend)
                if state == 'installed':
                    recovery.assert_called_once_with('board', report, backend=backend)
                    self.assertTrue(result['ok'])
                else:
                    recovery.assert_not_called()
                    self.assertFalse(result['ok'])
                    self.assertEqual(json.loads(report.read_text())['state'], state)

    def test_install_receipt_follows_the_terminal_remote_state(self):
        from monitor.v21.q_support import recovery

        for phase, chosen in (('committed', 'candidate'), ('restored', 'previous'),
                              ('ready', None), ('unverified', None)):
            with self.subTest(phase=phase), TemporaryDirectory() as folder:
                receipt = Path(folder) / 'installed_pair.json'
                backend = Mock(serial='board')
                previous = {'identity': {'firmware_sha256': 'old'}}
                candidate = {'identity': {'firmware_sha256': 'new'}}
                receipt.write_text(json.dumps(previous))
                with (patch.object(recovery, 'RECEIPT', receipt),
                      patch.object(recovery, 'user_receipt_path', return_value=receipt.with_name('user.json'))):
                    marker = receipt.with_name('pending_install_'+recovery.board_key(backend.serial)+'.json')
                    self.assertNotEqual(recovery.install_pending_path(backend.serial), marker)
                    marker.write_text(json.dumps(dict(serial='board', folder='/tmp/v21-install.test',
                                                     previous=previous, candidate=candidate)))
                    self.assertEqual(recovery.install_pending_path(backend.serial), marker)
                    backend.remote.return_value = json.dumps(
                        {'phase': 'committed' if phase == 'unverified' else phase})
                    if phase == 'unverified':
                        backend.preflight.side_effect = RuntimeError('Hash remoto distinto')
                    if chosen is None:
                        with self.assertRaises(RuntimeError):
                            recovery.reconcile_install(backend)
                        self.assertTrue(marker.exists())
                        self.assertEqual(json.loads(receipt.read_text()), previous)
                    else:
                        expected = candidate if chosen == 'candidate' else previous
                        recovery.reconcile_install(backend)
                        backend.preflight.assert_called_once_with(expected)
                        self.assertFalse(marker.exists())
                        self.assertEqual(json.loads(receipt.with_name('user.json').read_text()), expected)
                        self.assertEqual(json.loads(receipt.read_text()), previous)

    def test_prepare_installs_only_after_confirming_empty_target(self):
        from contextlib import nullcontext
        from monitor.v21.q_support import initial_package, service

        for state in ('empty', 'occupied', 'old_containers'):
            with self.subTest(state=state), TemporaryDirectory() as folder:
                report = Path(folder)/'report.json'
                archive = Path(folder)/'scope-v21-install.zip'
                archive.touch()
                backend = Mock()
                apps = [{'name': 'Mi App', 'status': 'running' if state == 'occupied' else 'stopped'}]
                backend.remote.side_effect = ([json.dumps({'apps': apps}), '', 'false']*2
                                              + ['', '', 'scope-v21-old' if state == 'old_containers' else ''])
                with (
                    patch.object(service, 'board_owner', return_value=nullcontext()),
                    patch.object(service, 'install_pending_path', return_value=Path(folder)/'install'),
                    patch.object(service, 'pending_path', return_value=Path(folder)/'recovery'),
                    patch.object(initial_package, 'package_payload', return_value='payload'),
                    patch.object(initial_package, 'install_initial', return_value={'verification': True}) as installer,
                ):
                    result = service.prepare('board', report, backend=backend, package=archive)
                if state != 'empty':
                    self.assertFalse(result['ok'])
                    installer.assert_not_called()
                else:
                    self.assertTrue(result['ok'])
                    installer.assert_called_once_with(backend, 'payload')

    def test_initial_install_checks_build_before_import(self):
        from monitor.v21.q_support import initial_package

        for error in (None, 'compile', 'relay', 'verify'):
            with self.subTest(error=error):
                firmware = b'expected firmware'
                identity = {'firmware_sha256': hashlib.sha256(firmware).hexdigest(),
                            'relay_sha256': hashlib.sha256(b'relay').hexdigest()}
                board = Mock(remote='/home/arduino/ArduinoApps/scope-v21', serial='board')
                backend = Mock(serial='board')
                backend.sha.side_effect = [
                    'wrong relay hash' if error == 'relay' else identity['relay_sha256'],
                    identity['firmware_sha256'],
                ]
                backend.preflight.return_value = {'identity': identity}
                relay = Mock(new_relay='/cache/relay', new_relay_id=None)
                if error == 'verify':
                    backend.safe_profile.side_effect = RuntimeError('Sin perfil seguro')
                    relay.start_new_relay.side_effect = lambda *_: setattr(relay, 'new_relay_id', 'owned-relay')

                def compile_board(folder):
                    folder.mkdir()
                    (folder/'sketch.ino.bin').write_bytes(b'other firmware' if error == 'compile' else firmware)

                board.compile.side_effect = compile_board
                with (patch.object(initial_package, 'Board', return_value=board),
                      patch.object(initial_package, 'verify_board',
                                   side_effect=lambda _: board.compile.assert_called_once()) as verify,
                      patch.object(initial_package, 'ProductionBackend', return_value=relay)):
                    payload = ({}, {'identity': identity}, {'app.yaml': b'name: Scope V21'}, b'relay')
                    if error is None:
                        result = initial_package.install_initial(backend, payload)
                        self.assertEqual(result['identity'], identity)
                        verify.assert_called_once_with(board)
                        board.create.assert_called_once()
                        board.start.assert_called_once_with(initial=True)
                        relay.start_new_relay.assert_called_once()
                        backend.safe_profile.assert_called_once_with(identity)
                    elif error == 'compile':
                        with self.assertRaisesRegex(RuntimeError, 'compilador'):
                            initial_package.install_initial(backend, payload)
                        board.create.assert_not_called()
                        board.start.assert_not_called()
                        verify.assert_not_called()
                    elif error == 'relay':
                        with self.assertRaisesRegex(RuntimeError, 'relay transferido'):
                            initial_package.install_initial(backend, payload)
                        relay.start_new_relay.assert_not_called()
                        board.create.assert_not_called()
                        board.stop.assert_not_called()
                        board.shell.assert_any_call('rm', '-f', '/cache/relay/unoq_stream')
                        board.shell.assert_any_call('rmdir', '/cache/relay')
                    else:
                        with self.assertRaisesRegex(RuntimeError, 'Sin perfil seguro'):
                            initial_package.install_initial(backend, payload)
                        board.shell.assert_any_call('docker', 'stop', '--time', '3', 'owned-relay')
                        board.stop.assert_called_once()
                        self.assertFalse(any(call.args[:2] == ('docker', 'rm')
                                             for call in board.shell.call_args_list))

    def test_board_initial_start_skips_stop_for_new_app(self):
        from monitor.v21.q_support.board import Board

        board = Mock(config={'ready_boot': True}, remote='/home/arduino/ArduinoApps/scope-v21')
        with patch('monitor.v21.memory_contract.verify_board') as verify:
            Board.start(board, initial=True)
        verify.assert_called_once_with(board)
        board.stop.assert_not_called()
        board._prepare_bootloader.assert_called_once()
        board.cli.assert_called_once_with('app', 'start', board.remote)

    def test_archives_and_compatibility_routes(self):
        for base in ('monitor','arduino'):
            for version in ('v17','v18','v19'):
                with self.subTest(base=base,version=version):
                    original=ROOT/base/version
                    archived=ROOT/base/'historico'/version
                    self.assertTrue(archived.is_dir())
                    self.assertFalse(original.exists())
                    self.assertFalse(original.is_symlink())

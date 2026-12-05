import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from monitor.v21.io.receiver_lifecycle import ReceiverLifecycle
from monitor.v21 import paths
from monitor.v21.q_support import recovery
from monitor.v21.q_support.board import Board
from monitor.v21.receiver import unoq_usb


class PortablePathsTests(unittest.TestCase):
    def test_bundled_adb_discovery_by_platform(self):
        for platform, base, name in (
            ('darwin', 'Library/Arduino15', 'adb'),
            ('linux', '.arduino15', 'adb'),
            ('win32', 'Arduino15', 'adb.exe'),
        ):
            with self.subTest(platform=platform), TemporaryDirectory() as work:
                home = Path(work)
                bundle = home / base / 'packages/arduino/tools/adb'
                for version in ('9.0.0', '32.0.0'):
                    program = bundle / version / name
                    program.parent.mkdir(parents=True)
                    program.touch()
                with (patch.dict(os.environ, {'LOCALAPPDATA': work, 'UNOQ_ADB': ''}),
                      patch.object(Path, 'home', return_value=home),
                      patch.object(unoq_usb.sys, 'platform', platform),
                      patch.object(unoq_usb.shutil, 'which',
                                   side_effect=lambda cmd: cmd if Path(cmd).is_file() else None)):
                    self.assertEqual(unoq_usb.adb_path(), str(bundle / '32.0.0' / name))

    def test_runtime_paths_under_override(self):
        with TemporaryDirectory() as work, patch.dict(os.environ, {'ARDUSCOPIO_DATA_DIR': work}):
            root = Path(work).resolve()
            self.assertEqual(ReceiverLifecycle.prepare_journal().parent, root / 'diagnosticos/sessions')
            marker = recovery.install_pending_path('portable-test')
            self.assertTrue(marker.is_relative_to(root / 'q'))
            self.assertTrue(recovery.pending_path('portable-test').is_relative_to(root / 'q'))

    def test_checkout_uses_project_paths_by_default(self):
        with patch.dict(os.environ, {'ARDUSCOPIO_DATA_DIR': ''}):
            root = paths.RESOURCE_ROOT
            self.assertEqual(paths.diagnostics_dir(), root / 'diagnosticos/resultados_v21')
            self.assertEqual(paths.preparation_logs_dir(), root / 'diagnosticos/resultados_autoload_v21')
            self.assertEqual(paths.captures_dir(), root / 'capturas/v19')
            self.assertTrue(recovery.install_pending_path('portable-test').is_relative_to(root / '.local/q'))

    def test_bundled_distribution_uses_user_paths_by_default(self):
        with (patch.dict(os.environ, {'ARDUSCOPIO_DATA_DIR': ''}),
              patch.object(paths, 'RESOURCE_ROOT', paths.BUNDLED_ROOT)):
            self.assertEqual(paths.diagnostics_dir(), paths.user_data_dir() / 'diagnosticos')

    def test_selected_device_takes_precedence_over_default_serial(self):
        config = dict(serial='project-default', remote_app='/somewhere', local_app='local')
        with (patch.dict(os.environ, {'UNOQ_SERIAL': 'environment-default'}),
              patch('monitor.v21.q_support.board.adb_path', return_value='adb')):
            self.assertEqual(Board(config, serial='selected').serial, 'selected')
            self.assertEqual(Board(config).serial, 'environment-default')

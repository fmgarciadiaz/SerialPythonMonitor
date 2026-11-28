import hashlib
import json
import unittest
from pathlib import Path
from unittest.mock import Mock

ROOT=Path(__file__).resolve().parents[2]

class V21CloneTest(unittest.TestCase):
    def test_firmware_and_relay_sources_match_v20(self):
        v21_evolved = {'sketch.ino', 'acquisition.h', 'acquisition_storage.h', 'high_rate_profile.h', 'native_profiles.h', 'wav.h', 'wav_queue.h', 'wav_dma.h', 'wav_protocol.h', 'config_relay_protocol.h', 'unoq_config_stream.c'}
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

    def test_archives_and_compatibility_routes(self):
        for base in ('monitor','arduino'):
            for version in ('v17','v18','v19'):
                with self.subTest(base=base,version=version):
                    original=ROOT/base/version
                    archived=ROOT/base/'historico'/version
                    self.assertTrue(archived.is_dir())
                    self.assertFalse(original.exists())
                    self.assertFalse(original.is_symlink())

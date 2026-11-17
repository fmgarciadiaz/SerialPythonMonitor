import unittest
from pathlib import Path
from experiments.v20.ready_spin.stage import OLD, NEW, candidate

ROOT = Path(__file__).resolve().parents[2]

class ReadySpinTest(unittest.TestCase):
    def test_only_yield_removed_and_reapplication_rejected(self):
        source = (ROOT / 'arduino/v20/relay/base_verifier.c').read_bytes()
        staged = candidate({'base_verifier.c': source, 'other': b'same'})
        self.assertEqual(staged['base_verifier.c'], source.replace(OLD, NEW, 1))
        self.assertEqual(staged['other'], b'same')
        with self.assertRaises(ValueError):
            candidate(staged)
        with self.assertRaises(ValueError):
            candidate({'base_verifier.c': source.replace(OLD, b'drift')})

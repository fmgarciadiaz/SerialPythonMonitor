import unittest
from pathlib import Path
from experiments.v20.relay_timing.stage import EDITS, candidate, candidate_2424

ROOT = Path(__file__).resolve().parents[2]

class RelayTimingStageTest(unittest.TestCase):
    def test_2424_instruments_only_66_tick_profile(self):
        original = (ROOT / 'arduino/v20/relay/unoq_config_stream.c').read_bytes()
        source = {'unoq_config_stream.c': original}
        result = candidate_2424(source)
        expected = candidate(source)['unoq_config_stream.c'].replace(
            b'checker.period==((3488U<<16)|67U)',
            b'checker.period==((3488U<<16)|66U)', 1)
        self.assertEqual(result['unoq_config_stream.c'], expected)
        self.assertEqual(source['unoq_config_stream.c'], original)
        with self.assertRaises(ValueError):
            candidate_2424(result)

    def test_isolated_reversible_and_reapplication(self):
        original = (ROOT / 'arduino/v20/relay/unoq_config_stream.c').read_bytes()
        source = {'unoq_config_stream.c': original, 'other': b'unchanged'}
        result = candidate(source)
        self.assertEqual(source['unoq_config_stream.c'], original)
        self.assertEqual(result['other'], b'unchanged')
        modified = result['unoq_config_stream.c']
        with self.assertRaises(ValueError):
            candidate(result)
        for old, new in reversed(EDITS):
            self.assertEqual(modified.count(new), 1)
            modified = modified.replace(new, old, 1)
        self.assertEqual(modified, original)

    def test_each_anchor_drift_rejected(self):
        source = (ROOT / 'arduino/v20/relay/unoq_config_stream.c').read_bytes()
        for old, _ in EDITS:
            with self.subTest(anchor=old[:50]):
                with self.assertRaises(ValueError):
                    candidate({'unoq_config_stream.c': source.replace(old, b'drift', 1)})

if __name__ == '__main__':
    unittest.main()

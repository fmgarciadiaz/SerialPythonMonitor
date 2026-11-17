import copy
import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools import build_rate22_relay_v20 as tool
from monitor.v20.q_support.board import source_files


def fixtures():
    folder = tool.ROOT/'arduino/v20/relay'
    relay = {p.relative_to(folder).as_posix(): p.read_bytes() for p in source_files(folder)}
    sketch = {n: (tool.ROOT/'arduino/v20/oscilloscope/sketch'/n).read_bytes()
              for n in ('native_profiles.h', 'high_rate_profile.h')}
    from tests.v20.rate22_fixture import baseline
    sketch,relay=baseline(sketch),baseline(relay)
    receipt = {'relay_sources': tool.hashes(relay), 'v20_sources':
               {'sketch/'+n: hashlib.sha256(b).hexdigest() for n, b in sketch.items()}}
    return sketch, relay, receipt


class RelayBuildTest(unittest.TestCase):
    def test_prepare_changes_only_two_headers_and_retains_baseline(self):
        sketch, relay, receipt = fixtures()
        original = copy.deepcopy((sketch, relay, receipt))
        result = tool.prepare(sketch, relay, receipt)
        self.assertEqual({n for n in relay if relay[n] != result[n]},
                         {'native_profiles.h', 'high_rate_profile.h'})
        self.assertIn(b'{8, 1, 72, 3488}', result['native_profiles.h'])
        self.assertEqual((sketch, relay, receipt), original)

    def test_reject_mismatched_receipt_and_pair(self):
        sketch, relay, receipt = fixtures()
        broken = dict(relay, **{'base_verifier.c': b'drift'})
        with self.assertRaises(ValueError): tool.prepare(sketch, broken, receipt)
        broken = dict(sketch, **{'native_profiles.h': b'drift'})
        with self.assertRaises(ValueError): tool.prepare(broken, relay, receipt)

    def test_bad_firmware_gate_before_board_or_output(self):
        with tempfile.TemporaryDirectory(dir=tool.ROOT/'diagnosticos/resultados_v20') as temp:
            output = Path(temp)/'new'
            with patch.object(tool, 'validate_build', return_value={'variant': 'frame-copy'}), \
                 patch.object(tool, 'Board') as board, patch.object(tool, 'board_owner') as owner:
                with self.assertRaises(ValueError):
                    tool.main(['--serial','test','--firmware-build-report','invalid','--output',str(output)])
                board.assert_not_called(); owner.assert_not_called()
                self.assertFalse(output.exists())

    def test_higher_rates_paired_with_firmware_and_receipt(self):
        from tools import build_wav_current_v20 as firmware
        folder = tool.ROOT/'arduino/v20/relay'
        relay = {p.relative_to(folder).as_posix(): p.read_bytes() for p in source_files(folder)}
        sketch_dir = tool.ROOT/'arduino/v20/oscilloscope/sketch'
        sketch = {n: (sketch_dir/n).read_bytes() for n in ('native_profiles.h', 'high_rate_profile.h')}
        receipt = {'relay_sources': tool.hashes(relay), 'v20_sources':
                   {'sketch/'+n: hashlib.sha256(b).hexdigest() for n, b in sketch.items()}}
        with patch.object(firmware, 'checked_local'):
            staged = firmware.candidate_sources(receipt, 'test', 'higher-rates')
        result = tool.prepare(sketch, relay, receipt, 'higher-rates')
        self.assertEqual({n for n in relay if relay[n] != result[n]},
                         {'native_profiles.h', 'high_rate_profile.h'})
        for n in sketch: self.assertEqual(staged[n], result[n])
        self.assertIn(b'{14, 1, 152, 5952}', result['native_profiles.h'])
        with self.assertRaises(ValueError): tool.prepare(sketch, relay, receipt, 'unknown')
        drift = dict(receipt, relay_sources={})
        with self.assertRaises(ValueError): tool.prepare(sketch, relay, drift, 'higher-rates')
        with patch.object(tool, 'validate_build', return_value={'variant': 'higher-rates'}):
            self.assertEqual(tool.validate_firmware('unused', 'test', 'higher-rates')['variant'], 'higher-rates')
            with self.assertRaises(ValueError): tool.validate_firmware('unused', 'test')

    def test_higher_rates15_matches_firmware_and_rejects_drift(self):
        from tools import build_wav_current_v20 as firmware
        folder = tool.ROOT/'arduino/v20/relay'
        relay = {p.relative_to(folder).as_posix(): p.read_bytes() for p in source_files(folder)}
        sketch_dir = tool.ROOT/'arduino/v20/oscilloscope/sketch'
        sketch = {n: (sketch_dir/n).read_bytes() for n in ('native_profiles.h', 'high_rate_profile.h')}
        receipt = {'relay_sources': tool.hashes(relay), 'v20_sources':
                   {'sketch/'+n: hashlib.sha256(b).hexdigest() for n, b in sketch.items()}}
        original = copy.deepcopy((sketch, relay, receipt))
        with patch.object(firmware, 'checked_local'):
            staged = firmware.candidate_sources(receipt, 'test', 'higher-rates15')
        result = tool.prepare(sketch, relay, receipt, variant='higher-rates15')
        for name in sketch: self.assertEqual(staged[name], result[name])
        self.assertEqual((sketch, relay, receipt), original)
        with self.assertRaises(ValueError):
            tool.prepare(sketch, dict(relay, **{'native_profiles.h': b'drift'}), receipt, variant='higher-rates15')
        with patch.object(tool, 'validate_build', return_value={'variant': 'higher-rates15'}):
            self.assertEqual(tool.validate_firmware('unused', 'test', 'higher-rates15')['variant'], 'higher-rates15')
            with self.assertRaises(ValueError): tool.validate_firmware('unused', 'test', 'higher-rates')

    def test_exact_control_mismatch_blocks_candidate_in_supervisor(self):
        self.assertLess(tool.JOB.index("status['control']=run('control')"),
                        tool.JOB.index("status['candidate']=run('candidate')"))
        self.assertIn("status['control'].get('sha256')!=expected", tool.JOB)


if __name__ == '__main__': unittest.main()

import unittest
from pathlib import Path
import json

from monitor.v21.receiver.unoq_acquisition import RATES, PROFILES

ROOT = Path(__file__).resolve().parents[2]

class TestV21SRAM3QueueExpansion(unittest.TestCase):
    def test_acquisition_storage_defines_40_max_slots(self):
        storage_header = (ROOT / 'arduino/v21/oscilloscope/sketch/acquisition_storage.h').read_text()
        self.assertIn('constexpr unsigned max_slots = 40;', storage_header)

    def test_paired_high_rate_profile_has_40_capacity(self):
        sketch_hr = (ROOT / 'arduino/v21/oscilloscope/sketch/high_rate_profile.h').read_text()
        relay_hr = (ROOT / 'arduino/v21/relay/high_rate_profile.h').read_text()
        self.assertEqual(sketch_hr, relay_hr)
        self.assertIn('scope_spi40(bits,channels,ticks,pairs)?40U:', sketch_hr)
        self.assertIn('(bits==10 && ticks==112 && pairs==5568)', sketch_hr)
        self.assertIn('(bits==14 && ticks==156 && pairs==5952)', sketch_hr)
        self.assertIn('ticks==66 || ticks==67', sketch_hr)

    def test_paired_native_profiles_contain_66_and_67(self):
        sketch_np = (ROOT / 'arduino/v21/oscilloscope/sketch/native_profiles.h').read_text()
        relay_np = (ROOT / 'arduino/v21/relay/native_profiles.h').read_text()
        self.assertEqual(sketch_np, relay_np)
        self.assertIn('{8, 1, 66, 3488}', sketch_np)
        self.assertIn('{8, 1, 67, 3488}', sketch_np)

    def test_monitor_native_profiles_contains_40_slots_for_candidates(self):
        p66 = [p for p in PROFILES if p.get('ticks') == 66 and p.get('bits') == 8]
        self.assertTrue(len(p66) > 0)
        self.assertEqual(p66[0].get('queue_slots'), 40)

        p67 = [p for p in PROFILES if p.get('ticks') == 67 and p.get('bits') == 8]
        self.assertTrue(len(p67) > 0)
        self.assertEqual(p67[0].get('queue_slots'), 40)

        p72 = [p for p in PROFILES if p.get('ticks') == 72 and p.get('bits') == 8]
        self.assertTrue(len(p72) > 0)
        self.assertEqual(p72[0].get('queue_slots'), 40)

    def test_monitor_rates_includes_2424_and_2388(self):
        self.assertIn(160000000 // 66, RATES)
        self.assertIn(160000000 // 67, RATES)

    def test_catalog_rates_for_8bits_includes_candidates(self):
        from monitor.v21.receiver.rate_catalog import catalog_rates
        cat = catalog_rates(8)
        self.assertIn(160000000 // 66, cat)
        self.assertIn(160000000 // 67, cat)
        self.assertIn(160000000 // 72, cat)

if __name__ == '__main__':
    unittest.main()

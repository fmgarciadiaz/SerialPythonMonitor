import unittest
from monitor.v21.radio.multiscan import scan_profiles
from monitor.v21.receiver.unoq_acquisition import Configuration

class Us222ProfilesTest(unittest.TestCase):
    def test_new_dual_rates_keep_all_scans_in_spi38_family(self):
        from monitor.v21.receiver.unoq_acquisition import RATES

        for bits, rates in ((8,(800000,714285,632411)), (10,(640000,588235,519480)),
                            (12,(540540,500000,437158)), (14,(434782,408163,363636))):
            with self.subTest(bits=bits):
                configs = scan_profiles(Configuration(bits, rates[0]))
                self.assertEqual(tuple(c.rate for c in configs), rates)
                self.assertTrue(all(c.channels == 2 and c.bits == bits for c in configs))
                self.assertTrue(all(c._native['queue_slots'] == 16 for c in configs))
                self.assertNotIn(rates[1], RATES)

    def test_private_extreme_uses_word_auxiliaries(self):
        from types import SimpleNamespace
        for period in (64,65):
            original=SimpleNamespace(bits=8,channels=1,period=period,node_pairs=3488)
            self.assertEqual([(c.period,c.node_pairs) for c in scan_profiles(original)],[(period,3488),(80,3488),(86,3488)])
    def test_private_10_bit_uses_native_auxiliaries(self):
        from types import SimpleNamespace
        original=SimpleNamespace(bits=10,channels=1,period=112,node_pairs=5568)
        result=scan_profiles(original)
        self.assertEqual([(c.period,c.node_pairs) for c in result],[(112,5568),(118,5568),(122,5568)])

    def test_private_14_bit_uses_native_auxiliaries(self):
        from types import SimpleNamespace
        original=SimpleNamespace(bits=14,channels=1,period=156,node_pairs=5952)
        result=scan_profiles(original)
        self.assertEqual([(c.period,c.node_pairs) for c in result],[(156,5952),(160,5952),(170,5952)])

    def test_highest_rates_use_known_auxiliaries(self):
        baseline=scan_profiles(Configuration(8,2000000))
        for rate in (2388059,):
            with self.subTest(rate=rate):
                result=scan_profiles(Configuration(8,rate))
                self.assertEqual(result[0].rate,rate)
                self.assertEqual(result[1:],baseline[1:])
        profiles=scan_profiles(Configuration(8,2424242))
        self.assertEqual([(c.period,c.node_pairs) for c in profiles],[(66,3488),(80,3488),(86,3488)])

    def test_222_retains_qualified_auxiliaries(self):
        result=scan_profiles(Configuration(8,2222222))
        baseline=scan_profiles(Configuration(8,2000000))
        self.assertEqual(result[0].rate,2222222)
        self.assertEqual([(c.period,c.node_pairs) for c in result[1:]],[(100,3456),(114,3456)])
        self.assertEqual(result[1:],baseline[1:])

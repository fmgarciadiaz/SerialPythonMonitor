import unittest
from types import SimpleNamespace
from monitor.v21.receiver.unoq_acquisition import Configuration,extreme_adc8,RATES
from monitor.v21.receiver.rate_catalog import catalog_rates,label
from monitor.v21.radio.output import acquisition_error

class ExtremeProfileTests(unittest.TestCase):
    def test_exact_profile_is_visible_and_marked(self):
        config=Configuration(8,2500000)
        self.assertTrue(extreme_adc8(config))
        self.assertEqual((config.period,config.node_pairs,config._native['queue_slots']),(64,3488,40))
        self.assertIn(2500000,RATES)
        self.assertIn(2500000,catalog_rates(8))
        self.assertEqual(label(config,str), '2,50 MHz · CH1 · 93 ns')
        self.assertAlmostEqual(config.dt_us, 0.4)
        self.assertIsNone(acquisition_error(config))
        self.assertFalse(extreme_adc8(Configuration(8,2424242)))

    def test_65_ticks_decodes_on_wire_but_is_not_selectable(self):
        rate = 160000000 // 65
        config = Configuration.from_wire(8, (3488 << 16) | 65)
        self.assertEqual((config.rate, config.channels, config._native['queue_slots']), (rate, 1, 40))
        self.assertNotIn(rate, RATES)
        self.assertNotIn(rate, catalog_rates(8))
        self.assertIsNotNone(acquisition_error(config))

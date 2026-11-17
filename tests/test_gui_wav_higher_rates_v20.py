import unittest
from types import SimpleNamespace
from unittest.mock import patch

from tools import gui_wav_current_v20 as gui


class HigherGuiTests(unittest.TestCase):
    def binding(self, variant='higher-rates', bits=8, ticks=67):
        return {'build': {'variant': variant}, 'target_bits': bits,
                'target_rate': 160000000 // ticks}

    def test_candidate_and_context_are_exact_and_restored(self):
        from monitor.v20.receiver import unoq_native
        original = unoq_native.PROFILES
        for variant, bits, ticks in [('higher-rates', 8, 67), ('higher-rates15', 10, 110)]:
            binding = self.binding(variant, bits, ticks)
            self.assertEqual(gui.candidate(binding)[:2], (bits, ticks))
            with gui.binding_context(binding):
                self.assertTrue(any(p['bits'] == bits and p['ticks'] == ticks for p in unoq_native.PROFILES))
            self.assertIs(unoq_native.PROFILES, original)
        with self.assertRaises(ValueError):
            gui.candidate(self.binding('higher-rates15', 8, 67))
        with self.assertRaises(ValueError):
            gui.candidate(dict(self.binding(), target_rate=True))

    def test_audio_guard_and_radio_cadence_scope(self):
        from monitor.v20 import radio_output, radio_output_panel
        binding = self.binding()
        good = SimpleNamespace(bits=8, rate=binding['target_rate'], _native=dict(ticks=67,node_pairs=3488,channels=1))
        wrong = SimpleNamespace(bits=8, rate=binding['target_rate'], _native=dict(ticks=67,node_pairs=1,channels=1))
        fallback = lambda config: 'blocked'
        poll = lambda *args: .123
        with patch.object(radio_output, 'acquisition_error', fallback), patch.object(radio_output_panel, 'acquisition_error', fallback), patch.object(radio_output_panel, 'radio_poll_interval', poll):
            restore = gui.candidate_audio_context(binding)
            try:
                self.assertIsNone(radio_output.acquisition_error(good))
                self.assertEqual(radio_output_panel.acquisition_error(wrong), 'blocked')
                source = SimpleNamespace(rate=40000)
                self.assertEqual(radio_output_panel.radio_poll_interval(source,good,40000,'RADIO'), .04)
                self.assertEqual(radio_output_panel.radio_poll_interval(source,wrong,40000,'RADIO'), .123)
                self.assertEqual(radio_output_panel.radio_poll_interval(source,good,40000,'OTHER'), .123)
            finally:
                restore()
            self.assertIs(radio_output_panel.radio_poll_interval, poll)
            self.assertIs(radio_output.acquisition_error, fallback)


if __name__ == '__main__':
    unittest.main()

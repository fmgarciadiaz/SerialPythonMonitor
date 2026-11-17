import unittest
from types import SimpleNamespace
from tools.rate22_context_v20 import profile_context,audio_context,RATE
from monitor.v20.receiver.unoq_acquisition import Configuration
from monitor.v20.receiver import unoq_native


class RateContextTests(unittest.TestCase):
    def test_process_only_rate_geometry_and_cleanup(self):
        original=unoq_native.PROFILES
        with profile_context():
            c=Configuration(8,RATE);self.assertEqual((c.period,c.node_pairs,c.channels),(72,3488,1))
            self.assertEqual(c._native['queue_slots'],16)
        self.assertIs(unoq_native.PROFILES,original)
        self.assertEqual(unoq_native.profile(8,RATE),next((p for p in original if p['bits']==8 and p['ticks']==72),None))

    def test_private_audio_cadence_does_not_change_other_profiles(self):
        from monitor.v20 import radio_output_panel as panel
        original=panel.radio_poll_interval;guard=panel.acquisition_error
        with profile_context():
            restore=audio_context()
            try:
                c=Configuration(8,RATE);s=SimpleNamespace(rate=40000,poll_interval=.04)
                self.assertIsNone(panel.acquisition_error(c));self.assertEqual(panel.radio_poll_interval(s,c,40000,'RADIO'),.08)
                self.assertEqual(panel.radio_poll_interval(s,c,40000,'FILTER'),.04)
                self.assertEqual(panel.radio_poll_interval(s,Configuration(14,40000),40000,'RADIO'),.04)
            finally:restore()
        self.assertIs(panel.radio_poll_interval,original);self.assertIs(panel.acquisition_error,guard)

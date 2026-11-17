import unittest
from types import SimpleNamespace
from unittest.mock import patch
from monitor.v20.radio_output_panel import radio_poll_interval


class RadioPollPolicyTests(unittest.TestCase):
    def test_combined_rate22_replenishes_at_40ms_only(self):
        source=SimpleNamespace(poll_interval=.123)
        with patch('monitor.v20.receiver.unoq_acquisition.experimental_adc8',return_value=True):
            self.assertEqual(radio_poll_interval(source,SimpleNamespace(rate=2222222),40000,'RADIO'),.04)
            self.assertEqual(radio_poll_interval(source,SimpleNamespace(rate=2000000),40000,'RADIO'),.08)
            self.assertEqual(radio_poll_interval(source,SimpleNamespace(rate=2222222),48000,'RADIO'),.123)
            self.assertEqual(radio_poll_interval(source,SimpleNamespace(rate=2222222),40000,'FILTER'),.123)
        with patch('monitor.v20.receiver.unoq_acquisition.experimental_adc8',return_value=False):
            self.assertEqual(radio_poll_interval(source,SimpleNamespace(rate=2222222),40000,'RADIO'),.123)


if __name__=='__main__':unittest.main()

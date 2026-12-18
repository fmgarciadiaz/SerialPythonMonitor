import unittest
from types import SimpleNamespace
from unittest.mock import patch
from monitor.v21.radio.output_panel import radio_poll_interval
from monitor.v21.receiver.unoq_acquisition import Configuration


class RadioPollPolicyTests(unittest.TestCase):
    def test_maximum_adc8_radio20_uses_fewer_status_queries(self):
        source = SimpleNamespace(poll_interval=.04)
        extreme = Configuration(8, 2500000)
        regular = Configuration(8, 2424242)
        self.assertEqual(radio_poll_interval(source, extreme, 20000, 'RADIO'), .08)
        self.assertEqual(radio_poll_interval(source, extreme, 20000, 'FILTER'), .04)
        self.assertEqual(radio_poll_interval(source, regular, 20000, 'RADIO'), .04)

    def test_combined_rate22_replenishes_at_40ms_only(self):
        source=SimpleNamespace(poll_interval=.123)
        with patch('monitor.v21.receiver.unoq_acquisition.experimental_adc8',return_value=True):
            self.assertEqual(radio_poll_interval(source,SimpleNamespace(rate=2222222),40000,'RADIO'),.04)
            self.assertEqual(radio_poll_interval(source,SimpleNamespace(rate=2000000),40000,'RADIO'),.08)
            self.assertEqual(radio_poll_interval(source,SimpleNamespace(rate=2222222),48000,'RADIO'),.123)
            self.assertEqual(radio_poll_interval(source,SimpleNamespace(rate=2222222),40000,'FILTER'),.123)
        with patch('monitor.v21.receiver.unoq_acquisition.experimental_adc8',return_value=False):
            self.assertEqual(radio_poll_interval(source,SimpleNamespace(rate=2222222),40000,'RADIO'),.123)


if __name__=='__main__':unittest.main()

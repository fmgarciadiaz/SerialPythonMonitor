import unittest
from pathlib import Path
from experiments.v20.accept_throttle.stage import OLD, NEW, candidate

class AcceptThrottleTest(unittest.TestCase):
    def test_staging_is_scoped_and_rejects_drift(self):
        root = Path(__file__).resolve().parents[2]
        source = (root/'arduino/v20/relay/unoq_config_stream.c').read_bytes()
        result = candidate({'unoq_config_stream.c': source, 'other': b'same'})
        self.assertEqual(result['unoq_config_stream.c'], source.replace(OLD, NEW, 1))
        self.assertEqual(result['other'], b'same')
        with self.assertRaises(ValueError): candidate(result)
        with self.assertRaises(ValueError): candidate({'unoq_config_stream.c': source.replace(OLD,b'drift')})

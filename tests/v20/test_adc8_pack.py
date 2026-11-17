import unittest
from pathlib import Path
from experiments.v20.adc8_pack.stage import candidate

class PackStageTests(unittest.TestCase):
    def test_only_single_eight_bit_branch_changes(self):
        p=Path(__file__).resolve().parents[2]/'arduino/v20/oscilloscope/sketch/sample_packing.h'
        from tests.v20.rate22_fixture import baseline
        original=baseline({'sample_packing.h':p.read_bytes()})['sample_packing.h'];result=candidate({'sample_packing.h':original})
        self.assertEqual(set(result),{'sample_packing.h','pack8.h'})
        self.assertEqual(original.split(b'    if (bits == 16)')[1],result['sample_packing.h'].split(b'    if (bits == 16)')[1])
        with self.assertRaises(ValueError):candidate(result)

import unittest,json
from experiments.v20.packed8_queue.stage import candidate
from experiments.v20.adc8_poll250.stage import candidate as poll_candidate
from tools.build_wav_current_v20 import ROOT,candidate_sources
from tools.build_rate22_relay_v20 import prepare
from monitor.v20.q_support.working_pair import RECEIPT
from monitor.v20.q_support.board import source_files

class PackedStage(unittest.TestCase):
    def test_paired_copy_and_bounded_source_changes(self):
        def files(path):return {p.relative_to(path).as_posix():p.read_bytes() for p in source_files(path)}
        sketch=files(ROOT/'arduino/v20/oscilloscope/sketch');relay=files(ROOT/'arduino/v20/relay')
        baseline,paired_base=poll_candidate(sketch,relay);result,paired=candidate(sketch,relay)
        self.assertEqual(paired,paired_base)
        self.assertEqual(set(result)-set(baseline),{'packed8_queue.h'})
        self.assertEqual({k for k in baseline if baseline[k]!=result[k]},{'acquisition.h','sketch.ino'})
        self.assertEqual(result['acquisition.h'].count(b'scope_packed8_queue::active('),1)
        self.assertEqual(result['sketch.ino'].count(b'scope_packed8_queue::active('),1)
        receipt=json.loads(RECEIPT.read_text());serial=receipt['identity']['board_serial']
        self.assertEqual(candidate_sources(receipt,serial,'higher-rates-pack8'),result)
        self.assertEqual(prepare(sketch,relay,receipt,variant='higher-rates-pack8'),paired)
        with self.assertRaises(ValueError):candidate(result,paired)

import unittest
from pathlib import Path
from experiments.v20.frame_copy.stage import candidate


class FrameCopyTests(unittest.TestCase):
    def test_scope_and_ownership_unchanged(self):
        root=Path(__file__).resolve().parents[2]/'arduino/v20/oscilloscope/sketch'
        from tests.v20.rate22_fixture import baseline
        original=baseline({p.name:p.read_bytes() for p in root.iterdir() if p.is_file()})
        result=candidate(original)
        self.assertEqual({k for k in result if result[k]!=original.get(k)}, {'sketch.ino','frame_copy.h'})
        a=result['sketch.ino'].decode();b=original['sketch.ino'].decode()
        worker=lambda s:s.split('static void output_worker(')[1].split('void setup()')[0]
        self.assertEqual(worker(a),worker(b))
        body=a.split('static scope_batch2::Half prepare_batch_half')[1].split('static void process_batch_command')[0]
        self.assertLess(body.index('scope_frame_copy::copy('),body.index('early_slot_release(half)'))
        self.assertIn('if(scope_batch2::early_slot_release(half)) k_sem_give(&spi40_free);',body)
        with self.assertRaises(ValueError):candidate(result)

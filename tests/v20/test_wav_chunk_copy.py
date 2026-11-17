import unittest
from pathlib import Path
from experiments.v20.wav_chunk_copy.stage import candidate


class CopyStageTests(unittest.TestCase):
    def baseline(self):
        from tests.v20.pcm_fixture import original_sources
        return original_sources()

    def test_only_validation_copy_and_new_header_change(self):
        original = self.baseline()
        changed = candidate(original)
        self.assertEqual({k for k in changed if changed[k] != original.get(k)},
                         {'wav.h', 'wav_dma.h', 'pcm_copy.h'})
        body = changed['wav.h'].decode()
        self.assertLess(body.index('valid_codes(r.samples,r.count)'),
                        body.index('wav_hw::publish(queue.tail'))
        self.assertIn('if(reason==scope_control::OK)', body)
        self.assertIn('queue.publish(r.count)', body)

    def test_drift_rejected(self):
        original = self.baseline()
        original['wav_dma.h'] = original['wav_dma.h'].replace(b'for(unsigned i=0;i<count;',
                                                           b'for(unsigned i=1;i<count;')
        with self.assertRaises(ValueError):
            candidate(original)

import unittest
from pathlib import Path
from experiments.v20.prepare_profile.stage import instrument,NAMES
from experiments.v20.wav_chunk_profile.collector import Collector


class PrepareProfileTests(unittest.TestCase):
    def test_only_spi_preparation_is_instrumented(self):
        root=Path(__file__).resolve().parents[2]/'arduino/v20/oscilloscope/sketch'
        from tests.v20.rate22_fixture import baseline
        original=baseline({p.name:p.read_bytes() for p in root.iterdir() if p.is_file()})
        staged=instrument(original)
        self.assertEqual({n for n in staged if staged[n]!=original.get(n)}, {'sketch.ino','profile.h'})
        text=staged['sketch.ino'].decode()
        worker=lambda s:s.split('static void output_worker(')[1].split('void setup()')[0]
        self.assertEqual(worker(text),worker(original['sketch.ino'].decode()))
        self.assertIn('wav_profile::finish(wav_profile::WordCopy,copied);',text)
        self.assertIn('wav_profile::finish(wav_profile::SlotRelease,released);',text)
        self.assertIn('++wav_profile::batches%16U',text)
        self.assertIn('get16(packet+6)==20',text)
        with self.assertRaises(ValueError):instrument(staged)

    def test_schema_requires_complete_snapshot_and_uses_clock(self):
        c=Collector(NAMES)
        for slot,name in enumerate(NAMES):
            words=(1,160000000,0,160000000) if name=='clock_hz' else (10,16000,0,4000)
            for word,value in enumerate(words):c.feed(7,0xd7010000|(slot<<8)|word,value)
        self.assertEqual(len(c.completed),1)
        stats=c.completed[-1]['stats'];self.assertEqual(tuple(stats),NAMES)
        self.assertAlmostEqual(stats['word_copy']['mean_us'],10)
        self.assertFalse(c.report()['performance_acceptance_eligible'])

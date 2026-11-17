import unittest
import struct
import zlib
from pathlib import Path
from experiments.v20.wav_chunk_profile.stage import instrument
from experiments.v20.wav_chunk_profile.collector import Collector,Stream,NAMES


class ProfileTests(unittest.TestCase):
    @staticmethod
    def frame(seq,tag,value,dropped=0):
        p=bytearray(992)
        struct.pack_into('<4sHHII',p,0,b'SCP1',4,20,seq,972)
        struct.pack_into('<IIIIHBBIII',p,48,2000000,0,dropped,0,0,8,1,80,0,2)
        struct.pack_into('<II',p,108,tag,value)
        struct.pack_into('<I',p,988,zlib.crc32(p[:988]))
        return p

    def test_stream_fragments_crc_sequence_and_drops_remain_strict(self):
        stream=Stream();first=self.frame(1,0xd7010000,7)
        stream.feed(first[:100]);self.assertEqual(stream.frames,0)
        stream.feed(first[100:]);self.assertEqual(stream.frames,1)
        with self.assertRaisesRegex(ValueError,'sequence'):stream.feed(self.frame(3,0xd7010001,10))
        bad=self.frame(1,0xd7010000,7);bad[200]=1
        with self.assertRaisesRegex(ValueError,'CRC'):Stream().feed(bad)
        with self.assertRaisesRegex(ValueError,'acquisition'):Stream().feed(self.frame(1,0xd7010000,7,dropped=1))

    def test_complete_snapshot_64bit_and_incomplete_rejected(self):
        c=Collector()
        fields={}
        for slot,name in enumerate(NAMES):
            values=(1,160000000,0,160000000) if name=='clock_hz' else (10,1000,1,100)
            for word,value in enumerate(values):fields[0xd7010000|(slot<<8)|word]=value
        for tag,value in list(fields.items())[:-1]:c.feed(9,tag,value)
        self.assertFalse(c.completed)
        tag,value=list(fields.items())[-1];c.feed(9,tag,value)
        self.assertEqual(len(c.completed),1)
        self.assertEqual(c.completed[0]['stats']['copy']['ticks'],(1<<32)|1000)
        self.assertFalse(c.report()['performance_acceptance_eligible'])
        for tag,value in fields.items():c.feed(9,tag,value)
        self.assertEqual(len(c.completed),1)

    def test_mutating_or_invalid_fragment_fails(self):
        c=Collector();c.feed(1,0xd7010000,10)
        with self.assertRaises(ValueError):c.feed(1,0xd7010000,11)
        with self.assertRaises(ValueError):c.feed(1,0xd701ff00,0)
        with self.assertRaises(ValueError):c.feed(1,0x00010000,0)

    def test_exact_source_patch_and_unchanged_baseline(self):
        from tests.v20.pcm_fixture import original_sources
        baseline=original_sources()
        staged=instrument(baseline)
        self.assertEqual(set(n for n in staged if staged[n]!=baseline.get(n)),
            {'sketch.ino','batch_command.h','wav.h','wav_dma.h','profile.h'})
        self.assertNotIn(b'wav_profile',baseline['wav.h'])
        self.assertIn(b'scope_wav::decode(p,992,out.wav)',staged['batch_command.h'])
        self.assertIn(b'if(scope_wav::get16(r.samples+2*i)>4095)',staged['wav.h'])
        self.assertIn(b'seal(packet);',staged['sketch.ino'])
        with self.assertRaises(ValueError):instrument(staged)


if __name__=='__main__':unittest.main()

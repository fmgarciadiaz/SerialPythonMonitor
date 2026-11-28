"""Protocol bytes and validation survive removal of temporary copies."""
import struct
import unittest
import zlib
import numpy as np
from monitor.v21.receiver import unoq_wav as wav

class WavEncodeTests(unittest.TestCase):
    def test_chunk_matches_wire_reference_for_dtypes_and_views(self):
        values=np.arange(960,dtype=np.uint16)%4096
        for codes in (values[:480],values[::2],values[:480].astype('>u2'),values[:480].astype(np.int64)):
            reference=bytearray(992)
            struct.pack_into('<4sHHII',reference,0,b'SCP1',4,13,0x80000001,972)
            struct.pack_into('<IIHH',reference,16,123,480,len(codes),0)
            reference[28:28+2*len(codes)]=codes.astype('<u2').tobytes()
            struct.pack_into('<I',reference,988,zlib.crc32(reference[:988]))
            before=codes.copy()
            self.assertEqual(wav.chunk(0x80000001,123,480,codes),bytes(reference))
            np.testing.assert_array_equal(codes,before)
        for codes in (np.array([-1]),np.array([4096]),np.array([1.5]),np.array([],dtype=int)):
            with self.assertRaises(ValueError):wav.chunk(0x80000001,123,0,codes)

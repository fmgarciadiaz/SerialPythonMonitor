import struct,unittest,zlib
from tools.relay_wire_metrics_v19 import WireMetrics,queue_has_headroom

class WireAudioTests(unittest.TestCase):
    def test_queue_capacity_uses_actual_slots(self):
        self.assertTrue(queue_has_headroom(5,16))
        self.assertFalse(queue_has_headroom(16,16))
        self.assertFalse(queue_has_headroom(4,4))
        self.assertFalse(queue_has_headroom(0,0))
    def test_playing_phase_recognizes_20_and_40_khz(self):
        for rate in (20000,40000):
            observer=WireMetrics()
            p=bytearray(992)
            struct.pack_into('<4sHHII',p,0,b'SCP1',4,12,0,972)
            struct.pack_into('<IIBBHIIII',p,16,0x80000001,7,2,0,30,480,0,400000,rate)
            struct.pack_into('<II',p,44,7,30)
            struct.pack_into('<I',p,988,zlib.crc32(p[:988]))
            observer.feed(p)
            self.assertTrue(observer.playing)
            self.assertEqual(observer.phase,'playing')
            p[24]=0;struct.pack_into('<I',p,988,zlib.crc32(p[:988]))
            observer.feed(p)
            self.assertFalse(observer.playing)
            self.assertEqual(observer.phase,'stopped')

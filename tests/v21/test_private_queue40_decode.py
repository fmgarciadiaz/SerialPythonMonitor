import struct,unittest,zlib
from unittest.mock import patch
from tools.v21_combined_radio_probe import queue40_configuration
from monitor.v21.receiver import unoq_config_decoder as decoder
from monitor.v21.receiver.unoq_acquisition import Configuration
from monitor.v21.receiver.unoq_usb import ProtocolError

def frame(peak):
    p=bytearray(992)
    struct.pack_into('<4sHHII',p,0,b'SCP1',4,20,0,972)
    struct.pack_into('<IIIIii',p,16,0,0,0,0,992,0)
    struct.pack_into('<IIIIHBBIII',p,48,2388059,0,0,0,0,8,1,67,0,0)
    struct.pack_into('<8I',p,84,3488,0,peak,0,0,1,0,0)
    struct.pack_into('<I',p,988,zlib.crc32(p[:988]))
    return bytes(p)

class PrivateQueueTests(unittest.TestCase):
    def test_private_bound_accepts_33_and_40_but_rejects_41(self):
        base=decoder._wire_configuration
        decoder.ConfigurationDecoder().feed(frame(33))
        with patch.object(decoder,'_wire_configuration',lambda b,e:queue40_configuration(b,e,base)):
            for peak in (33,40):
                d=decoder.ConfigurationDecoder();d.feed(frame(peak))
                self.assertEqual(d.status['queue_slots'],40)
            with self.assertRaises(ProtocolError):decoder.ConfigurationDecoder().feed(frame(41))
        self.assertEqual(Configuration(8,2388059)._native['queue_slots'],40)
        self.assertEqual(queue40_configuration(8,Configuration(8,2222222).request_period,base)._native['queue_slots'],40)

"""RADIO uses the advertised format; WAV/Synth retain legacy chunk geometry."""
import struct,unittest
import numpy as np
from monitor.v21.receiver.unoq_config_receiver import OutputReceiver
from monitor.v21.receiver import unoq_wav as wav

class Radio:
    radio_audio=True
    live=True
    def __len__(self):return 400000
class Legacy:
    live=True
    def __len__(self):return 400000
class Connection:
    wav_firmware=True

class NegotiationTests(unittest.TestCase):
    def test_format_is_selected_per_begin_and_real_service_frame(self):
        for source,slots,points,marker in ((Radio(),22,640,1),(Radio(),30,480,0),(Legacy(),22,480,0)):
            r=OutputReceiver(Connection(),lambda _:None)
            sent=[]
            r._wav_send=sent.append
            r.wav_status=wav.Status(0x80000001,0,wav.State.IDLE,0,0,0,0,0,40000,7,slots)
            r.wav_request(1,source,40000)
            self.assertEqual(r.wav_chunk_points,points)
            r.wav_status=wav.Status(0x80000002,r.wav_session,wav.State.BUFFERING,0,slots,0,0,len(source),40000,7,slots)
            r._wav_chunk_codes=lambda start,end:np.zeros(end-start,dtype=np.uint16)
            r.service_wav()
            packet=sent[-1]
            self.assertEqual(struct.unpack_from('<H',packet,6)[0],13)
            self.assertEqual(struct.unpack_from('<H',packet,24)[0],points)
            self.assertEqual(packet[26],marker)

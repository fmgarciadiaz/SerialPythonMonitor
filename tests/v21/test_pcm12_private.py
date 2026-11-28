"""Private lossless transport and exact queue binding; product stays unchanged."""
import struct,unittest,zlib
import numpy as np
from experiments.v21.pcm12.codec import pack,unpack
from experiments.v21.pcm12.protocol import chunk
from experiments.v21.pcm12.host import status,binding
from monitor.v21.receiver import unoq_wav as wav
from monitor.v21.receiver.unoq_usb import ProtocolError

class PCM12Tests(unittest.TestCase):
    def test_lengths_values_padding_and_frame_crc(self):
        rng=np.random.default_rng(4)
        for n in range(1,641):
            values=rng.integers(0,4096,n,dtype=np.uint16)
            data=pack(values)
            np.testing.assert_array_equal(unpack(data,n),values)
            self.assertEqual(len(data),(n*12+7)//8)
            if n%2:
                self.assertEqual(data[-1]&240,0)
                with self.assertRaises(ValueError):unpack(data[:-1]+bytes([data[-1]|128]),n)
        frame=chunk(0x80000001,12,640,np.array([0,4095,2048],dtype=np.uint16))
        self.assertEqual(frame[26],1)
        self.assertEqual(zlib.crc32(frame[:988]),struct.unpack_from('<I',frame,988)[0])
        for values in ([-1],[4096],[1.5]):
            with self.assertRaises(ValueError):pack(np.asarray(values))
    def test_bound_status_and_protocol_restored(self):
        p=bytearray(992)
        struct.pack_into('<4sHHII',p,0,b'SCP1',4,12,0,972)
        struct.pack_into('<IIBBHIIII',p,16,0x80000001,123,2,0,22,1280,640,40000,40000)
        struct.pack_into('<II',p,44,7,22)
        struct.pack_into('<I',p,988,zlib.crc32(p[:988]))
        original=(wav.CHUNK,wav.chunk,wav.status)
        self.assertEqual(wav.status(p).queue_slots,22)
        with binding():
            self.assertEqual(wav.CHUNK,640)
            self.assertEqual(wav.status(p).queue_slots,22)
            broken=bytearray(p);struct.pack_into('<H',broken,26,23)
            struct.pack_into('<I',broken,988,zlib.crc32(broken[:988]))
            with self.assertRaises(ProtocolError):status(broken)
        self.assertEqual((wav.CHUNK,wav.chunk,wav.status),original)

    def test_mcu_unpack_matches_codes_and_keeps_bounds(self):
        import subprocess,tempfile
        from pathlib import Path
        root=Path(__file__).resolve().parents[2]
        code=r'''#include <cassert>
#include <cstring>
#include "experiments/v21/pcm12/pcm12.h"
int main(){
 uint8_t packed[960]{};uint16_t out[642];
 for(unsigned n=1;n<=640;++n){
  std::memset(packed,0,sizeof packed);
  auto value=[n](unsigned i){return (i*37+n*11)&4095U;};
  for(unsigned i=0;i<n;++i){unsigned bit=i*12,byte=bit/8,shift=bit%8,v=value(i)<<shift;
   packed[byte]|=uint8_t(v);packed[byte+1]|=uint8_t(v>>8);
  }
  std::memset(out,0xa5,sizeof out);
  assert(scope_pcm12::unpack(out+1,packed,n,scope_pcm12::bytes(n)));
  assert(out[0]==0xa5a5 && out[n+1]==0xa5a5);
  for(unsigned i=0;i<n;++i)assert(out[i+1]==value(i));
  assert(!scope_pcm12::unpack(out+1,packed,n,scope_pcm12::bytes(n)-1));
  if(n&1){packed[scope_pcm12::bytes(n)-1]|=0x80;
   assert(!scope_pcm12::unpack(out+1,packed,n,scope_pcm12::bytes(n)));}
 }
 assert(!scope_pcm12::unpack(out,packed,0,0));
 assert(!scope_pcm12::unpack(out,packed,641,962));
}'''
        with tempfile.TemporaryDirectory() as d:
            source=Path(d)/'test.cpp';source.write_text(code);binary=Path(d)/'test'
            subprocess.run(['c++','-std=c++17','-fsanitize=address,undefined','-I',str(root),str(source),'-o',str(binary)],check=True,capture_output=True)
            subprocess.run([str(binary)],check=True,capture_output=True)

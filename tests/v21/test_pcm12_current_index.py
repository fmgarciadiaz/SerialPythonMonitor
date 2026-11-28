"""Exact old/new DAC ownership comparison at the private 22x640 geometry."""
from pathlib import Path
import subprocess,tempfile,unittest
ROOT=Path(__file__).resolve().parents[2]
class CurrentIndexTests(unittest.TestCase):
    def test_equivalence_and_single_descriptor_read(self):
        sketch={p.name:p.read_bytes() for p in (ROOT/'arduino/v21/oscilloscope/sketch').iterdir() if p.is_file()}
        relay={p.name:p.read_bytes() for p in (ROOT/'arduino/v21/relay').iterdir() if p.is_file()}
        source=r'''
#include <cassert>
#include <cstdint>
#include "current_index.h"
int main(){
 constexpr uint32_t base=0x20070000,neutral=0x20001000,B=1280,S=22;
 static_assert(wav_current_candidate::slots==S && wav_current_candidate::points==640);
 uint32_t lengths[S];
 for(unsigned mode=0;mode<4;++mode){
  for(unsigned i=0;i<S;++i)lengths[i]=mode==0?B:mode==1?2:mode==2?0:(i*123+18)%B;
  const uint32_t counts[]={0,1,2,3,31,640,1278,1279,1280,1281,UINT32_MAX};
  for(uint32_t address=base-4;address<=base+S*B+4;++address)for(uint32_t left:counts){
   int expected=-1;
   for(unsigned slot=0;slot<S;++slot){uint32_t begin=base+slot*B;
    if(address>=begin && address<begin+B && left<=B && (address-begin)%2==0 && address-begin+left==lengths[slot]){expected=int(slot);break;}}
   unsigned reads=0;
   int actual=wav_current_candidate::current(address,left,base,neutral,[&](unsigned i){++reads;assert(i<S);return lengths[i];});
   assert(actual==expected && reads<=1);
  }
 }
 assert(wav_current_candidate::current(neutral,999,base,neutral,[](unsigned){assert(false);return 0;})==-2);
}
'''
        with tempfile.TemporaryDirectory() as d:
            folder=Path(d);(folder/'current_index.h').write_bytes(sketch['current_index.h'])
            (folder/'test.cpp').write_text(source)
            subprocess.run(['c++','-std=c++17','-O2','-fsanitize=address,undefined',str(folder/'test.cpp'),'-o',str(folder/'test')],check=True,capture_output=True)
            subprocess.run([str(folder/'test')],check=True,capture_output=True)

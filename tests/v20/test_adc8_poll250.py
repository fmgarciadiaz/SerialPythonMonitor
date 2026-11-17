import unittest,subprocess,tempfile
from pathlib import Path
from experiments.v20.adc8_poll250.stage import candidate,OLD,NEW
from experiments.v20.higher_rates.profile import candidate as rate_candidate
from tools.build_wav_current_v20 import ROOT
from monitor.v20.q_support.board import source_files

class PollStage(unittest.TestCase):
    def files(self,path):return {p.relative_to(path).as_posix():p.read_bytes() for p in source_files(path)}
    def test_only_poll_change_beyond_previous_pair(self):
        sketch=self.files(ROOT/'arduino/v20/oscilloscope/sketch');relay=self.files(ROOT/'arduino/v20/relay')
        before={**sketch};baseline,base_relay=rate_candidate(sketch,relay)
        result,paired=candidate(sketch,relay)
        self.assertEqual(paired,base_relay);self.assertEqual(sketch,before)
        self.assertEqual({k for k in result if result[k]!=baseline[k]},{'acquisition.h'})
        self.assertEqual(result['acquisition.h'].replace(NEW,OLD),baseline['acquisition.h'])
        with self.assertRaises(ValueError):candidate(result,paired)
        with self.assertRaises(ValueError):candidate(dict(sketch,**{'acquisition.h':sketch['acquisition.h']+b'\n'}),relay)
    def test_poll_scope_is_only_new_adc8_candidates(self):
        source=b'''#include <cassert>
unsigned bits,period,pairs,channels,last;
unsigned node_pairs(){return pairs;} bool single(){return channels==1;}
constexpr unsigned DMA_POLL_MS=1;
unsigned K_MSEC(unsigned x){return x*1000;} unsigned K_USEC(unsigned x){return x;}
void k_sleep(unsigned x){last=x;}
void poll(){'''+NEW+b'''}
int main(){for(unsigned b:{8U,10U,12U,14U,16U})for(unsigned t:{66U,67U,72U,80U,104U})for(unsigned n:{3488U,3456U})for(unsigned c:{1U,2U}){
bits=b;period=t;pairs=n;channels=c;poll();
assert(last==((b==8 && c==1 && n==3488 && (t==66 || t==67))?250U:1000U));}}
'''
        source=b'#include <initializer_list>\n'+source
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);(p/'test.cpp').write_bytes(source)
            subprocess.run(['c++','-std=c++17','-Wall','-Wextra','-Werror',str(p/'test.cpp'),'-o',str(p/'run')],check=True,capture_output=True)
            subprocess.run([str(p/'run')],check=True)

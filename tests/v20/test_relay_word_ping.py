import unittest,tempfile,subprocess
from pathlib import Path
from experiments.v20.relay_word_ping.stage import candidate,OLD,NEW
from tools.build_wav_current_v20 import ROOT

class WordPing(unittest.TestCase):
    def test_byte_crc_equivalence(self):
        source=(ROOT/'arduino/v20/relay/base_verifier.c').read_bytes()
        changed=candidate({'base_verifier.c':source})['base_verifier.c']
        self.assertEqual(changed.replace(NEW,OLD),source)
        with self.assertRaises(ValueError):candidate({'base_verifier.c':changed})
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)
            for name,data in (('reference',source),('optimized',changed)):
                (p/(name+'.c')).write_bytes(b'#define main '+name.encode()+b'_unused_main\n'+data+b'\nvoid '+name.encode()+b'_ping(uint8_t*p,uint32_t s){static int initialized;if(!initialized){init_crc();initialized=1;}ping(p,s);}\n')
            (p/'test.c').write_text('''#include <stdint.h>
#include <string.h>
#include <assert.h>
void reference_ping(uint8_t*,uint32_t);void optimized_ping(uint8_t*,uint32_t);
static void check(uint32_t s){uint8_t a[1008],b[1008];unsigned off=s&7;memset(a,165,sizeof a);memset(b,165,sizeof b);reference_ping(a+off,s);optimized_ping(b+off,s);assert(!memcmp(a,b,sizeof a));}
int main(void){for(uint32_t s=0;s<65536;++s)check(s);uint32_t x=0x94abcd25;for(unsigned i=0;i<10000;++i){x^=x<<13;x^=x>>17;x^=x<<5;check(x);}for(unsigned i=0;i<32;++i){check(1U<<i);check(~(1U<<i));}check(UINT32_MAX);return 0;}
''')
            subprocess.run(['cc','-O2','-std=c11','-Wall','-Wextra','-Werror','-Wno-unused-function','-Wno-unused-variable','-I',str(ROOT/'arduino/v20/relay'),str(p/'reference.c'),str(p/'optimized.c'),str(p/'test.c'),'-lm','-o',str(p/'run')],check=True,capture_output=True)
            subprocess.run([str(p/'run')],check=True,timeout=30)

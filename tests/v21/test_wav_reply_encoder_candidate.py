"""Compare the integrated reply encoder with its frozen reference, including unaligned buffers."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
SKETCH = ROOT / 'arduino/v21/oscilloscope/sketch'
CANDIDATE = SKETCH / 'wav_protocol.h'
REFERENCE = ROOT / 'tests/v21/fixtures/wav_reply_reference.h'

WRAPPER = r'''
#define scope_wav scope_wav_FUNCTION
#include "HEADER"
extern "C" void FUNCTION(unsigned char *p, const unsigned *v) {
    scope_wav::active_rate=v[8];
    scope_wav::Reply r={v[1],v[2],static_cast<uint8_t>(v[3]),static_cast<uint8_t>(v[4]),
        static_cast<uint16_t>(v[5]),v[6],v[7],v[9]};
    scope_wav::encode(p,v[0],r);
}
'''
MAIN = r'''
#include <cstdint>
#include <cstdio>
#include <cstring>
extern "C" void original(unsigned char *, const unsigned *);
extern "C" void candidate(unsigned char *, const unsigned *);
static uint32_t seed=0x734c02ab;
static uint32_t random_word() { seed^=seed<<13; seed^=seed>>17; seed^=seed<<5; return seed; }
int main() {
    for (unsigned trial=0;trial<20000;++trial) {
        unsigned v[10]; for (auto &x:v) x=random_word();
        if (trial<6) { for(auto &x:v) x=trial&1 ? 0xffffffffU : 0; v[8]=trial==2?20000:trial==3?40000:trial==4?50000:v[8]; }
        for (unsigned offset=0;offset<4;++offset) {
            unsigned char a[1000],b[1000]; memset(a,0xa5,sizeof a); memset(b,0xa5,sizeof b);
            original(a+offset,v); candidate(b+offset,v);
            if (memcmp(a,b,sizeof a)) { std::fprintf(stderr,"mismatch trial %u offset %u\n",trial,offset); return 1; }
        }
    }
}
'''

class WavReplyCandidateTests(unittest.TestCase):
    def test_matches_production_under_sanitizers(self):
        compiler = os.environ.get('CXX') or shutil.which('clang++') or shutil.which('g++')
        if not compiler:
            self.skipTest('C++ compiler unavailable')
        with tempfile.TemporaryDirectory() as temp:
            temp = Path(temp)
            for name, header in [('original', REFERENCE), ('candidate', CANDIDATE)]:
                (temp / (name + '.cpp')).write_text(WRAPPER.replace('HEADER', str(header)).replace('FUNCTION', name))
            (temp / 'main.cpp').write_text(MAIN)
            exe = temp / 'check'
            subprocess.run([compiler, '-std=c++11', '-O2', '-g', '-fsanitize=address,undefined',
                            '-fno-omit-frame-pointer', '-I', str(SKETCH),
                            str(temp / 'original.cpp'), str(temp / 'candidate.cpp'),
                            str(temp / 'main.cpp'), '-o', str(exe)], check=True)
            subprocess.run([str(exe)], check=True)

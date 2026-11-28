"""Host-side checks of the paired V21 WAV command validators and PCM decode."""
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]

class HybridPCMTest(unittest.TestCase):
    def test_protocol_and_unpack_under_sanitizers(self):
        source = r'''
#define main relay_base_main
#include "base_verifier.c"
#undef main
#include "config_relay_protocol.h"
#include "wav_protocol.h"
#include "pcm12.h"
#include "pcm_copy.h"
#include "wav_queue.h"
#include <cassert>
static void seal(uint8_t *p) { put32(p+988,crc32(p,988)); }
static void frame(uint8_t *p, unsigned count, unsigned marker) {
 memset(p,0,992); memcpy(p,"SCP1",4); p[4]=4; p[6]=13;
 put32(p+8,0x80000001); put32(p+12,972); put32(p+16,4);
 p[24]=count; p[25]=count>>8; p[26]=marker; seal(p);
}
static void check(uint8_t *p,bool firmware,bool relay) {
 scope_wav::Request r{}; assert(scope_wav::decode(p,992,r)==firmware);
 assert(dual_command(p)==relay);
}
int main() {
 init_crc(); uint8_t p[992]; scope_wav::Request r{};
 frame(p,480,0); p[28]=0xff;p[29]=0x0f;seal(p);check(p,true,true);
 assert(scope_wav::decode(p,992,r) && !r.packed12 && scope_wav_copy::valid_codes(r.samples,r.count));
 uint16_t dst[640]{};scope_wav_copy::copy_codes(dst,r.samples,r.count);assert(dst[0]==4095);
 p[29]=0x10;seal(p);check(p,true,false);assert(!scope_wav_copy::valid_codes(p+28,480));
 frame(p,640,1);p[28]=0x23;p[29]=0x51;p[30]=0x67;seal(p);check(p,true,true);
 assert(scope_wav::decode(p,992,r) && r.packed12);
 assert(scope_pcm12::unpack(dst,r.samples,r.count,960) && dst[0]==0x123 && dst[1]==0x675);
 frame(p,1,1);p[28]=0xbc;p[29]=0x0a;seal(p);check(p,true,true);
 assert(scope_pcm12::unpack(dst,p+28,1,2) && dst[0]==0xabc);
 p[29]=0xfa;seal(p);check(p,false,false);
 frame(p,481,0);check(p,false,false);frame(p,641,1);check(p,false,false);
 frame(p,1,2);check(p,false,false);frame(p,1,0);p[27]=1;seal(p);check(p,false,false);
 frame(p,1,0);p[30]=1;seal(p);check(p,false,false);
 frame(p,1,1);p[28]^=1;check(p,false,false);
 wav::Queue q;q.begin(3,1280);assert(q.accepts(0,640));q.publish(640);
 assert(!q.accepts(0,640) && q.accepts(640,640));q.publish(640);q.release();assert(q.played==640);
 wav::Queue legacy;legacy.begin(4,1000);assert(legacy.accepts(0,480,480));legacy.publish(480);
 assert(!legacy.accepts(0,480,480) && !legacy.accepts(480,479,480));
 assert(legacy.accepts(480,480,480));legacy.publish(480);
 assert(legacy.accepts(960,40,480) && !legacy.accepts(960,41,480));
 assert(!legacy.accepts(960,40,0) && !legacy.accepts(960,40,641));
 scope_wav::Reply reply{};uint8_t status[992];scope_wav::encode(status,0,reply);
 assert(get32(status+44)==7 && get32(status+48)==22);
}
'''
        with tempfile.TemporaryDirectory() as temp:
            src = Path(temp) / 'test.cpp'
            src.write_text(source)
            exe = Path(temp) / 'test'
            subprocess.run(['c++', '-std=c++17', '-O1', '-fsanitize=address,undefined',
                            '-I' + str(ROOT / 'arduino/v21/relay'),
                            '-I' + str(ROOT / 'arduino/v21/oscilloscope/sketch'),
                            str(src), '-o', str(exe)], check=True, capture_output=True)
            subprocess.run([str(exe)], check=True, capture_output=True)

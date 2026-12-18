"""Exercise private SRAM geometry and paired capacity under sanitizers."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from experiments.v21.node_prefetch.queue16_high_stage import faster_candidate

ROOT=Path(__file__).resolve().parents[2]
PROGRAM=r'''
#include <cstdint>
#define CONFIG_DCACHE_LINE_SIZE 32
constexpr unsigned SERIAL_BLOCK_PAIRS=512;
#include "acquisition_storage.h"
#include "acquisition_memory.h"
#include "high_rate_profile.h"
#include <cassert>
int main() {
    static_assert(scope_acquisition_memory::fits<scope_storage::Storage>(), "reserved SRAM tail");
    static scope_storage::Storage store;
    for (unsigned pairs: {5568U,5952U,7488U}) {
        assert(store.bind(true,16,pairs));
        for(unsigned i=0;i<16;++i) {
            auto &n=store.at(i,16,true);
            assert(n.single_samples && !n.samples);
            n.single_samples[0].ch1=uint16_t(i+1);
            n.single_samples[pairs-1].ch1=uint16_t(100+i);
        }
        for(unsigned i=0;i<16;++i) {
            auto &n=store.at(i,16,true);
            assert(n.single_samples[0].ch1==i+1);
            assert(n.single_samples[pairs-1].ch1==100+i);
        }
    }
    assert(store.bind(false,16,4176));
    for(unsigned i=0;i<16;++i) {
        auto &n=store.at(i,16,false);
        assert(n.samples && !n.single_samples);
        n.samples[0].ch1=uint16_t(i+1);
        n.samples[4175].ch2=uint16_t(100+i);
    }
    for(unsigned i=0;i<16;++i) {
        auto &n=store.at(i,16,false);
        assert(n.samples[0].ch1==i+1);
        assert(n.samples[4175].ch2==100+i);
    }
    assert(!store.bind(false,40,4176));
    assert(!store.bind(true,16,8193));
    assert(store.bind(true,40,3488));
    assert(store.bind(false,4,4176));
    assert(scope_queue_capacity(10,1,112,5568)==16);
    assert(scope_queue_capacity(14,1,156,5952)==16);
    assert(scope_queue_capacity(10,1,116,5568)==4);
    assert(scope_queue_capacity(8,1,66,3488)==40);
    assert(scope_queue_capacity(8,2,200,3888)==16);
    assert(scope_queue_capacity(16,2,2099,3456)==4);
}
'''

class Queue16CandidateTest(unittest.TestCase):
    def test_geometry_and_rebind(self):
        compiler=shutil.which('clang++') or shutil.which('g++')
        if not compiler:self.skipTest('C++ compiler unavailable')
        sketch=ROOT/'arduino/v21/oscilloscope/sketch';relay=ROOT/'arduino/v21/relay'
        read=lambda d:{p.name:p.read_bytes() for p in d.iterdir() if p.is_file()}
        s,r=read(sketch),read(relay)
        self.assertEqual(s['high_rate_profile.h'],r['high_rate_profile.h'])
        self.assertEqual(s['native_profiles.h'],r['native_profiles.h'])
        faster_sketch, faster_relay = faster_candidate(s, r)
        self.assertEqual(faster_sketch['high_rate_profile.h'], faster_relay['high_rate_profile.h'])
        self.assertEqual(faster_sketch['native_profiles.h'], faster_relay['native_profiles.h'])
        with tempfile.TemporaryDirectory() as t:
            folder=Path(t)
            for name,data in s.items():(folder/name).write_bytes(data)
            source=folder/'geometry.cpp';source.write_text('#include <initializer_list>\n'+PROGRAM)
            exe=folder/'geometry'
            subprocess.run([compiler,'-std=c++11','-fsanitize=address,undefined',str(source),'-o',str(exe)],check=True)
            subprocess.run([str(exe)],check=True)
            (folder / 'high_rate_profile.h').write_bytes(faster_sketch['high_rate_profile.h'])
            source.write_text(source.read_text().replace(
                '    assert(scope_queue_capacity(10,1,116,5568)==4);',
                '    assert(scope_queue_capacity(10,1,116,5568)==4);\n'
                '    assert(scope_queue_capacity(10,1,110,5568)==16);\n'
                '    assert(scope_queue_capacity(12,1,142,7488)==16);\n'
                '    assert(scope_queue_capacity(12,1,140,7488)==16);\n'
                '    assert(scope_queue_capacity(10,1,108,5568)==16);\n'
                '    assert(scope_queue_capacity(12,1,132,7488)==16);\n'
                '    assert(scope_queue_capacity(12,1,136,7488)==16);'))
            subprocess.run([compiler,'-std=c++11','-fsanitize=address,undefined',str(source),'-o',str(exe)],check=True)
            subprocess.run([str(exe)],check=True)

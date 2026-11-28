"""Check the lifetime invariant proposed for a private high-bit candidate."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[2]
PROGRAM=r'''
#include "pipelined_contract.h"
#include <cassert>
using scope_pipelined_trial::Ownership;
int main() {
    Ownership x;
    assert(x.submit() && x.submit() && x.submit() && !x.submit());
    assert(!x.complete(true)); // no copied frame yet
    assert(x.copied() && x.submit()); // reuse scratch while a frame is in flight
    assert(x.complete(true));
    x.seal(); assert(!x.submit() && !x.node_releasable());
    assert(x.copied() && x.copied() && x.copied());
    assert(x.complete(true) && x.complete(true) && x.complete(true));
    assert(x.node_releasable());
    Ownership failed; assert(failed.submit() && failed.copied());
    failed.seal(); assert(!failed.complete(false));
    assert(!failed.node_releasable() && !failed.complete(true));
}
'''
class PipelinedOwnershipTest(unittest.TestCase):
    def test_lifetime_and_failure(self):
        compiler=shutil.which('clang++') or shutil.which('g++')
        if not compiler:self.skipTest('C++ compiler unavailable')
        with tempfile.TemporaryDirectory() as temp:
            source=Path(temp)/'test.cpp';source.write_text(PROGRAM)
            exe=Path(temp)/'test'
            subprocess.run([compiler,'-std=c++11','-fsanitize=address,undefined',
                            '-I',str(ROOT/'experiments/v21/node_prefetch'),str(source),'-o',str(exe)],check=True)
            subprocess.run([str(exe)],check=True)

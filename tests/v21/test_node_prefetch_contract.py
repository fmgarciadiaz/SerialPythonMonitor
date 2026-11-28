"""Private ownership model only: does not qualify firmware timing or stability."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
PROGRAM = r'''
#include "node_leases.h"
#include <cassert>
using scope_prefetch::NodeLeases;
// Explore barriers before/after every reservation/completion, FIFO wrap, and
// stale/wrong/failed completions. Successful completions alone release leases.
void explore(NodeLeases state, unsigned borrowed, unsigned released, unsigned depth) {
    assert(state.size() == borrowed - released);
    assert(state.size() <= 2);
    auto bad = state;
    assert(!bad.complete(0xdeadbeef, true));
    assert(bad.size() == state.size());
    bad = state;
    assert(!bad.complete(released, false));
    assert(bad.size() == state.size());
    if (state.size() == 2) {
        bad = state;
        assert(!bad.complete(released + 1, true));
    }
    if (!depth) return;
    if (state.may_reserve()) {
        auto next = state;
        assert(next.reserve(borrowed));
        explore(next, borrowed + 1, released, depth - 1);
    }
    if (state.size()) {
        auto next = state;
        assert(next.complete(released, true));
        explore(next, borrowed, released + 1, depth - 1);
    }
    auto barrier = state;
    barrier.request_barrier();
    assert(!barrier.reserve(borrowed));
    assert(barrier.may_reconfigure() == (borrowed == released));
    if (barrier.size()) assert(!barrier.reset_after_barrier());
    for (unsigned id = released; id < borrowed; ++id)
        assert(barrier.complete(id, true));
    assert(barrier.reset_after_barrier());
    assert(barrier.may_reserve());
}
int main() {
    explore(NodeLeases{}, 0, 0, 20);
    scope_prefetch::EotCadence cadence;
    assert(cadence.observe(1, 0xfffffff0U) == 0);
    assert(cadence.observe(1, 0x10U) == 32); // cycle-counter wrap
    assert(cadence.observe(1, 0x10U) == 0); // two finals in same batch
    assert(cadence.observe(2, 800) == 0); // reconfiguration resets interval
    assert(cadence.observe(2, 900) == 100);
    NodeLeases wrap;
    assert(wrap.reserve(0xffffffffU));
    assert(wrap.reserve(0));
    assert(wrap.complete(0xffffffffU, true));
    assert(wrap.complete(0, true));
}
'''


class NodePrefetchContractTests(unittest.TestCase):
    def test_stage_is_private_and_preserves_completion_routing(self):
        from experiments.v21.node_prefetch.stage import candidate, deferred_candidate, scratch_only_candidate
        sketch = ROOT / 'arduino/v21/oscilloscope/sketch'
        original = {p.name: p.read_bytes() for p in sketch.iterdir() if p.is_file()}
        installed_source = original['sketch.ino']
        # Experiments are transforms of the pre-incorporation firmware. Freeze
        # that input so production can advance without silently restaging it.
        original['sketch.ino'] = (ROOT / 'tests/v21/fixtures/scratch_ready_reference.ino').read_bytes()
        result = candidate(original)
        changed = {name for name in result if original.get(name) != result[name]}
        self.assertEqual(changed, {'sketch.ino', 'acquisition.h', 'node_leases.h'})
        self.assertEqual(installed_source, (sketch / 'sketch.ino').read_bytes())
        source = result['sketch.ino'].decode()
        self.assertIn('!output_switch.pending() && !settings.pending()', source)
        self.assertIn('if(!leases.size()) return;', source)
        self.assertIn('const bool batch_prefetch=prefetch_active;', source)
        self.assertIn('if(batch_prefetch)', source)
        self.assertIn('else for(unsigned i=0;i<credits.nodes;++i) k_sem_give(&spi40_node_sent)', source)
        with self.assertRaises(ValueError):
            candidate(result)  # fail closed if accidentally applied twice
        deferred = deferred_candidate(original)['sketch.ino'].decode()
        self.assertIn('if(prefetch_active) ++prefetch_scratch_credits;', deferred)
        ready = deferred.index('    publish_ready(true);')
        wake = deferred.index('    publish_prefetch_scratch(); // DMA is armed;')
        wait = deferred.index('k_sem_take(&transfer_done, K_MSEC(50))', wake)
        self.assertLess(ready, wake)
        self.assertLess(wake, wait)
        simple = scratch_only_candidate(original)
        self.assertEqual({k for k in simple if simple[k] != original[k]}, {'sketch.ino'})
        self.assertEqual(simple['acquisition.h'], original['acquisition.h'])
        text = simple['sketch.ino'].decode()
        self.assertNotIn('prefetch_interval', text)
        self.assertIn('put32(frame+108,acquisition::send_previous)', text)
        self.assertIn('k_sem_take(&spi40_node_sent,K_FOREVER)', text)
        self.assertLess(text.index('publish_ready(true);'), text.index('publish_deferred_scratch(); // TX'))

    def test_ownership_interleavings_under_sanitizers(self):
        compiler = shutil.which('clang++') or shutil.which('g++')
        if not compiler:
            self.skipTest('C++ compiler unavailable')
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / 'contract.cpp'
            source.write_text(PROGRAM)
            exe = Path(temp) / 'contract'
            subprocess.run([compiler, '-std=c++11', '-O2',
                            '-fsanitize=address,undefined',
                            '-I', str(ROOT / 'experiments/v21/node_prefetch'),
                            str(source), '-o', str(exe)], check=True)
            subprocess.run([str(exe)], check=True)

import unittest
import subprocess
import tempfile
from pathlib import Path

from experiments.v20.higher_rates import profile
from experiments.v20.spi_rearm import stage
from tests.v20.test_higher_rates import sources


class SpiRearmStageTest(unittest.TestCase):
    def test_builder_and_gui_bind_same_variant(self):
        import json
        from tools.build_wav_current_v20 import ROOT,candidate_sources
        from tools.build_rate22_relay_v20 import prepare
        from monitor.v20.q_support.working_pair import RECEIPT
        from monitor.v20.q_support.board import source_files
        from tools.gui_wav_current_v20 import HIGHER_VARIANTS
        from tools.trial_higher_rates_v20 import candidate_rows
        def files(path):
            return {p.relative_to(path).as_posix():p.read_bytes() for p in source_files(path)}
        sketch=files(ROOT/'arduino/v20/oscilloscope/sketch');relay=files(ROOT/'arduino/v20/relay')
        receipt=json.loads(RECEIPT.read_text());variant='higher-rates-rearm'
        changed,paired=stage.candidate(sketch,relay)
        self.assertEqual(candidate_sources(receipt,receipt['identity']['board_serial'],variant),changed)
        self.assertEqual(prepare(sketch,relay,receipt,variant=variant),paired)
        self.assertIn(variant,HIGHER_VARIANTS)
        self.assertIn((8,67,3488),candidate_rows(variant))

    def test_source_bound_and_reversible(self):
        before = sources()
        staged, relay = stage.candidate(*before)
        rate, expected_relay = profile.candidate(*before)
        source = staged['sketch.ino']
        for old, new in reversed(stage.EDITS):
            self.assertEqual(source.count(new), 1)
            source = source.replace(new, old, 1)
        self.assertEqual(source, rate['sketch.ino'])
        self.assertEqual(relay, expected_relay)
        self.assertEqual(before, sources())
        body = staged['sketch.ino']
        self.assertLess(body.index(b'spi_dma_quiescent = false;', body.index(b'static int exchange()')), body.index(b'while (selected())'))
        self.assertIn(b'const bool tx_stopped = reset_dma(tx_dma);\n    const bool rx_stopped = reset_dma(rx_dma);\n    if (!tx_stopped || !rx_stopped)', body)
        self.assertIn(b'(SPI3->SR & SPI_SR_EOT) && tx_dma->CBR1 == 0 && rx_dma->CBR1 == 0', body)
        self.assertIn(b'(fault_sr || fault_dma) ? -EIO', body)
        self.assertIn(b'if (partial) { result = -ETIMEDOUT; break; }', body)

    def test_reject_drift_and_reapplication(self):
        sketch, relay = sources()
        with self.assertRaises(ValueError): stage.candidate(*stage.candidate(sketch, relay))
        with self.assertRaises(ValueError): stage.candidate(dict(sketch, **{'sketch.ino': sketch['sketch.ino'] + b'\n'}), relay)

    def test_state_and_guard_model(self):
        def exchange(previous, profile_ok=True, tx_busy=False, rx_busy=False, result_ok=True, tx_reset=True, rx_reset=True):
            skip = profile_ok and previous and not tx_busy and not rx_busy
            # Every entry invalidates the token; only successful final resets and transfer restore it.
            token = profile_ok and result_ok and tx_reset and rx_reset
            return skip, token
        self.assertEqual(exchange(False), (False, True))
        self.assertEqual(exchange(True), (True, True))
        for args in ({'tx_busy': True}, {'rx_busy': True}, {'profile_ok': False}):
            self.assertFalse(exchange(True, **args)[0])
        for args in ({'result_ok': False}, {'tx_reset': False}, {'rx_reset': False}, {'profile_ok': False}):
            self.assertFalse(exchange(True, **args)[1])
        # Busy represents either EN or RESET on either channel.
        body = stage.EDITS[1][1]
        self.assertIn(b'tx_dma->CCR & (DMA_CCR_EN | DMA_CCR_RESET)', body)
        self.assertIn(b'rx_dma->CCR & (DMA_CCR_EN | DMA_CCR_RESET)', body)
        self.assertIn(b'acquisition::bits == 8U && acquisition::single()', stage.EDITS[3][1])
        self.assertIn(b'acquisition::period == 67U && acquisition::node_pairs() == 3488U', stage.EDITS[3][1])

    def test_compiled_candidate_guard(self):
        guard=stage.EDITS[1][1].split(b'    if (!fast_rearm')[0]
        scope=stage.EDITS[3][1].split(b'static bool spi_rearm_profile() {')[1].split(b'\n}')[0]
        source=b'''#include <cassert>
#include <initializer_list>
constexpr unsigned DMA_CCR_EN=1,DMA_CCR_RESET=2;
struct Channel{unsigned CCR;};Channel tx{},rx{};Channel *tx_dma=&tx,*rx_dma=&rx;
namespace acquisition {unsigned bits,period,pairs,channels;
bool single(){return channels==1;}unsigned node_pairs(){return pairs;}}
bool spi_rearm_profile(){'''+scope+b'''}
bool skip(bool was_quiescent){'''+guard+b'''return fast_rearm;}
int main(){for(unsigned b:{8U,10U,12U,14U,16U})for(unsigned t:{66U,67U,72U})
for(unsigned n:{3488U,3456U})for(unsigned c:{1U,2U})for(unsigned txbits=0;txbits<4;++txbits)
for(unsigned rxbits=0;rxbits<4;++rxbits)for(bool previous:{false,true}){
acquisition::bits=b;acquisition::period=t;acquisition::pairs=n;acquisition::channels=c;
tx.CCR=txbits;rx.CCR=rxbits;
assert(skip(previous)==(previous&&b==8&&t==67&&n==3488&&c==1&&txbits==0&&rxbits==0));}}
'''
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);(p/'test.cpp').write_bytes(source)
            subprocess.run(['c++','-std=c++17','-Wall','-Wextra','-Werror',str(p/'test.cpp'),'-o',str(p/'run')],check=True,capture_output=True)
            subprocess.run([str(p/'run')],check=True)


if __name__ == '__main__': unittest.main()

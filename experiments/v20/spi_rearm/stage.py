"""In-memory SPI DMA rearm experiment; never deploys or changes source files."""
import hashlib

from experiments.v20.higher_rates.profile import candidate as rate_candidate

BASE_SHA = '3613642dc20b3ff5545584f752e234a7d6c9db3ba73c5251d7c1e41a8998ec15'
EDITS = (
    (b'#if defined(__GNUC__) && !defined(__clang__)\n__attribute__((optimize("O2")))\n#endif\nstatic int exchange() {\n    publish_ready(false);',
     b'static bool spi_dma_quiescent = false;\nstatic bool spi_rearm_profile();\n'
     b'#if defined(__GNUC__) && !defined(__clang__)\n__attribute__((optimize("O2")))\n#endif\nstatic int exchange() {\n'
     b'    const bool was_quiescent = spi_dma_quiescent;\n    spi_dma_quiescent = false;\n    publish_ready(false);'),
    (b'    if (!reset_dma(tx_dma) || !reset_dma(rx_dma)) {',
     b'    const bool fast_rearm = spi_rearm_profile() && was_quiescent &&\n'
     b'        !(tx_dma->CCR & (DMA_CCR_EN | DMA_CCR_RESET)) &&\n'
     b'        !(rx_dma->CCR & (DMA_CCR_EN | DMA_CCR_RESET));\n'
     b'    if (!fast_rearm && (!reset_dma(tx_dma) || !reset_dma(rx_dma))) {'),
    (b'    cache_invalidate(physical_rx, scope_spi16::physical_bytes);\n    return result;',
     b'    cache_invalidate(physical_rx, scope_spi16::physical_bytes);\n'
     b'    spi_dma_quiescent = spi_rearm_profile() && result == int(scope_spi16::physical_bytes);\n'
     b'    return result;'),
    (b'#include "acquisition.h"\n#include "high_rate_profile.h"',
     b'#include "acquisition.h"\n'
     b'static bool spi_rearm_profile() {\n'
     b'    return acquisition::bits == 8U && acquisition::single() &&\n'
     b'        acquisition::period == 67U && acquisition::node_pairs() == 3488U;\n}\n'
     b'#include "high_rate_profile.h"'),
)


def candidate(sketch, relay):
    source = sketch.get('sketch.ino', b'')
    if not isinstance(source, bytes) or hashlib.sha256(source).hexdigest() != BASE_SHA:
        raise ValueError('Sketch baseline drift or reapplication')
    changed, paired = rate_candidate(sketch, relay)
    source = changed['sketch.ino']
    for old, new in EDITS:
        if source.count(old) != 1:
            raise ValueError('Sketch anchor missing or ambiguous')
        source = source.replace(old, new, 1)
    changed['sketch.ino'] = source
    return changed, paired

"""Stage the existing constant-time DAC ownership candidate for V21."""
from pathlib import Path

from tools.build_wav_current_v20 import OLD, NEW

HEADER = Path(__file__).resolve().parents[2] / 'v20/wav_current_index/current_index.h'


def candidate(files: dict[str, bytes]) -> dict[str, bytes]:
    source = files['wav_dma.h']
    old = OLD.encode()
    include = b'#include "pcm_copy.h"'
    if source.count(old) != 1 or source.count(include) != 1 or 'current_index.h' in files:
        raise ValueError('Unrecognized V21 DAC ownership implementation')
    return {
        **files,
        'wav_dma.h': source.replace(old, NEW.encode(), 1).replace(
            include, include + b'\n#include "current_index.h"', 1),
        'current_index.h': HEADER.read_bytes(),
    }

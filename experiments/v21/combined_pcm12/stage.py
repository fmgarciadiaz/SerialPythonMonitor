"""Combine queue40, relay savings and lossless 640-sample PCM12 blocks."""
from experiments.v21.combined_margin.stage import candidate as combined
from experiments.v21.pcm12.stage import candidate as pcm12

def candidate(sketch,relay):
    sketch,relay=combined(sketch,relay)
    return pcm12(sketch,relay)

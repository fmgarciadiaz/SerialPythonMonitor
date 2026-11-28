"""Private matched queue40 + batch TCP + accept cadence candidate."""
from experiments.v21.queue40.stage import candidate as queue_candidate
from experiments.v21.relay_margin.stage import candidate as relay_candidate

def candidate(sketch,relay):
    sketch,relay=queue_candidate(sketch,relay)
    return sketch,relay_candidate(relay)

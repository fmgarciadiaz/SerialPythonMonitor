"""Dedicated Synth renderer: mutable controls cross as immutable parameters."""
from collections import deque
from time import perf_counter, thread_time

_source = None
_recent_render = deque(maxlen=32)

def initialize_worker():
    """Keep the audio renderer scheduled while its bounded pool is alive."""
    from multiprocessing.util import Finalize
    from monitor.v21.process_activity import MacActivity, acquisition_activity_mode
    mode = acquisition_activity_mode('synth')
    if mode == 'off':
        return
    activity = MacActivity(mode)
    # multiprocessing runs its finalizers on normal pool-worker shutdown.
    # This owns only this child; system/display idle sleep remains allowed.
    Finalize(None, activity.close, exitpriority=10)

def prepare(rate, parameters):
    global _source
    from monitor.v21.synth.fm_source import FMSource
    _source=FMSource(rate,parameters)
    _recent_render.clear()
    _source.prepare_audio()
    return True

def render(start,end,parameters,levels):
    if _source is None:raise RuntimeError('Synth renderer not prepared')
    wall_start=perf_counter()
    cpu_start=thread_time()
    if _source.parameters != parameters:_source.update(parameters)
    codes=(_source[start:end] if levels is None else
           _source.render_dac_codes(start,end,*levels))
    _recent_render.append(((perf_counter()-wall_start)*1000,
                           (thread_time()-cpu_start)*1000))
    wall,cpu=map(sum,zip(*_recent_render))
    return codes,dict(position=_source.position,active_notes=tuple(_source.voices),
        recent_render=dict(blocks=len(_recent_render),wall_ms=wall,cpu_ms=cpu),
        max_render_ms=_source.max_render_ms,total_render_ms=_source.total_render_ms,
        slow_render_blocks=_source.slow_render_blocks,
        compressor_gain=_source.compressor_gain)

"""Bound audio-only resampling updates; RF validation remains per packet."""
import math
import numpy as np
from monitor.v21.radio.stream import AudioResampler

class BufferedResampler(AudioResampler):
    def __init__(self,input_rate,output_rate,seconds=.004):
        super().__init__(input_rate,output_rate)
        self.minimum=max(1,math.ceil(input_rate*seconds))
        self.pending=[];self.pending_count=0
    def process(self,values):
        if not self.pending_count and len(values)>=self.minimum:return super().process(values)
        if len(values):
            self.pending.append(np.array(values,copy=True));self.pending_count+=len(values)
        if self.pending_count<self.minimum:return np.empty(0)
        return self.flush()
    def flush(self):
        if not self.pending_count:return np.empty(0)
        values=np.concatenate(self.pending);self.pending=[];self.pending_count=0
        return super().process(values)

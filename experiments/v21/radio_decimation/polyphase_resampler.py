"""Private exact-phase upfirdn equivalent of the existing sinc resampler."""
import numpy as np
from scipy.signal import upfirdn
from monitor.v21.radio.stream import AudioResampler

class PolyphaseAudioResampler(AudioResampler):
    def __init__(self,input_rate,output_rate):
        super().__init__(input_rate,output_rate)
        self.kernel=None
        if self.weights is not None:
            delay=((self.radius*self.denominator+self.numerator-1)//self.numerator)*self.numerator
            self.delay_outputs=delay//self.numerator
            self.kernel=np.zeros(delay+self.radius*self.denominator)
            offsets=np.arange(-self.radius+1,self.radius+1)
            for phase in range(self.denominator):
                self.kernel[delay+phase-offsets*self.denominator]=self.weights[phase]
    def process(self,values):
        if self.kernel is None:return super().process(values)
        self.buffer=np.concatenate((self.buffer,values));self.total+=len(values)
        stop=max(0,((self.total-self.radius)*self.denominator+self.numerator-1)//self.numerator)
        if stop<=self.output_count:return np.empty(0)
        padding=self.origin%self.numerator
        aligned=self.origin-padding
        source=np.pad(self.buffer,(padding,0)) if padding else self.buffer
        local_origin=aligned*self.denominator//self.numerator
        result=upfirdn(self.kernel,source,up=self.denominator,down=self.numerator)
        first=self.output_count-local_origin+self.delay_outputs
        output=result[first:first+stop-self.output_count]
        if len(output)!=stop-self.output_count:raise RuntimeError('Polyphase output grid mismatch')
        self.output_count=stop
        keep=max(self.origin,(stop*self.numerator)//self.denominator-self.radius)
        self.buffer=self.buffer[keep-self.origin:];self.origin=keep
        return output

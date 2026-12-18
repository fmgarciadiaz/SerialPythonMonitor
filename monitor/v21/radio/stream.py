"""Independent, uniformly sampled RADIO audio timeline."""
from types import SimpleNamespace
from fractions import Fraction
import numpy as np
from monitor.v21.history import SampleHistory
from monitor.v21.radio.am import AMDemodulator, RadioConfig
from monitor.v21.radio.noise_reducer import AdaptiveNoiseReducer


class AudioResampler:
    """Stateful windowed sinc conversion with bounded look-ahead latency."""
    def __init__(self, input_rate, output_rate):
        if not 8000 <= output_rate <= 48000:
            raise ValueError('FS audio fuera de rango')
        self.input_rate, self.output_rate = input_rate, output_rate
        self.radius = 64
        self.buffer = np.empty(0)
        self.origin = self.total = self.output_count = 0
        ratio=input_rate/output_rate
        fraction=Fraction(ratio).limit_denominator(4096)
        self.weights=None
        if abs(float(fraction)-ratio)<1e-12:
            self.numerator,self.denominator=fraction.numerator,fraction.denominator
            offsets=np.arange(-self.radius+1,self.radius+1)
            distance=np.arange(self.denominator)[:,None]/self.denominator-offsets
            self.weights=self._weights(distance)

    def _weights(self,distance):
        cutoff=.45*min(1,self.output_rate/self.input_rate)
        window=np.i0(8.6*np.sqrt(np.maximum(0,1-(distance/self.radius)**2)))/np.i0(8.6)
        weights=2*cutoff*np.sinc(2*cutoff*distance)*window
        return weights/weights.sum(axis=1)[:,None]

    def process(self, values):
        self.buffer = np.concatenate((self.buffer, values))
        self.total += len(values)
        ratio = self.input_rate / self.output_rate
        # Exact rational bounds prevent roundoff from publishing one output
        # before its final look-ahead sample arrives at a block boundary.
        if self.weights is not None:
            stop = max(0,((self.total-self.radius)*self.denominator+self.numerator-1)//self.numerator)
        else:
            stop = max(0, int(np.ceil((self.total-self.radius) / ratio)))
        if stop <= self.output_count:
            return np.empty(0)
        if self.weights is not None and self.denominator == 1:
            output = self._integer_stride_output(stop)
        else:
            count = stop - self.output_count
            # A phase repeats every denominator outputs. Only batch phases
            # when there are enough samples to amortize the Python loop.
            batch_phases = (self.weights is not None and
                            count >= max(128, 32 * self.denominator))
            output_indices=np.arange(self.output_count,stop)
            if self.weights is not None:
                phase=output_indices*self.numerator
                centers=phase//self.denominator
                if not batch_phases:
                    weights=self.weights[phase%self.denominator]
            else:
                positions = output_indices * ratio
                centers=np.floor(positions).astype(int)
                offsets = np.arange(-self.radius+1, self.radius+1)
                weights=self._weights((positions-centers)[:,None]-offsets)
            # Every output uses one contiguous 128-sample window. Gather those
            # windows directly instead of allocating full index/validity matrices.
            # Only startup needs left zero padding; the look-ahead keeps the right
            # edge in the available input. Retain padding for floating point edges.
            starts=centers-self.origin-self.radius+1
            left=max(0,-int(starts[0]))
            right=max(0,int(starts[-1])+2*self.radius-len(self.buffer))
            source=np.pad(self.buffer,(left,right)) if left or right else self.buffer
            windows=np.lib.stride_tricks.sliding_window_view(source,2*self.radius)
            if batch_phases:
                output = np.empty(count)
                for j in range(self.denominator):
                    samples = windows[starts[j]+left:starts[-1]+left+1:self.numerator]
                    output[j::self.denominator] = np.einsum(
                        'ij,j->i', samples, self.weights[phase[j] % self.denominator])
            else:
                samples=windows[starts+left]
                output=np.einsum('ij,ij->i',weights,samples)
        self.output_count = stop
        keep = max(self.origin, int(np.floor(stop*ratio))-self.radius)
        self.buffer = self.buffer[keep-self.origin:]
        self.origin = keep
        return output

    def _integer_stride_output(self, stop):
        first = self.output_count * self.numerator - self.origin - self.radius + 1
        last = (stop - 1) * self.numerator - self.origin - self.radius + 1
        left = max(0, -first)
        right = max(0, last + 2*self.radius - len(self.buffer))
        source = np.pad(self.buffer, (left, right)) if left or right else self.buffer
        windows = np.lib.stride_tricks.sliding_window_view(source, 2*self.radius)
        samples = windows[first+left:last+left+1:self.numerator]
        return np.einsum('ij,j->i', samples, self.weights[0])


class BufferedAudioResampler(AudioResampler):
    """Amortize small RF packets over <=4 ms of input, plus one packet.

    RF continuity remains checked by the demodulator on every call. Pending
    input is owned here; only audio publication is delayed. Large input blocks
    use the original path immediately. The sinc kernel and output grid do not
    change, and flush() drains pending input without inventing future samples.
    """
    def __init__(self,input_rate,output_rate):
        super().__init__(input_rate,output_rate)
        self.minimum_input=max(1,int(np.ceil(input_rate*.004)))
        self.pending_input=[]
        self.pending_input_count=0

    def process(self,values):
        if not self.pending_input_count and len(values)>=self.minimum_input:
            return super().process(values)
        if len(values):
            self.pending_input.append(np.array(values,copy=True))
            self.pending_input_count+=len(values)
        if self.pending_input_count<self.minimum_input:
            return np.empty(0)
        return self.flush()

    def flush(self):
        if not self.pending_input_count:return np.empty(0)
        values=np.concatenate(self.pending_input)
        self.pending_input=[]
        self.pending_input_count=0
        return super().process(values)


class RadioTimeline:
    """Audio history owned by its consumer, without mutable DSP state."""
    def __init__(self, output_rate=20000, capacity=200000):
        self.rate = output_rate
        self.counter = 0
        self.series = {name: SampleHistory(capacity) for name in ('RADIO','FILTER','Tiempo (us)')}
        self.sample_numbers = SampleHistory(capacity)
        self.scope_audio = SampleHistory(capacity)
        self.scope_filter = SampleHistory(capacity)

    def append(self, audio, filtered, first_time_us=None, *, scope_levels=None, filter_offset=None):
        count = len(audio)
        numbers = np.arange(self.counter,self.counter+count)
        self.sample_numbers.extend(numbers)
        times=numbers*(1e6/self.rate) if first_time_us is None else first_time_us+np.arange(count)*(1e6/self.rate)
        self.series['Tiempo (us)'].extend(times)
        self.series['RADIO'].extend(audio)
        if scope_levels is not None:
            offset, volume = scope_levels
            audio = 1.65 + (np.asarray(audio) - offset) * volume
        self.scope_audio.extend(audio)
        if filtered is not None:
            self.series['FILTER'].extend(filtered)
            if scope_levels is not None and filter_offset is not None:
                filtered = 1.65 + (np.asarray(filtered) - filter_offset) * volume
            self.scope_filter.extend(filtered)
        self.counter += count

    def scope_history(self, name):
        if name == 'RADIO':
            return self.scope_audio
        if name == 'FILTER':
            return self.scope_filter
        return self.series.get(name)

    def analysis_owner(self, owner):
        return SimpleNamespace(series=self.series,sample_numbers=self.sample_numbers,
            sample_counter=self.counter,current_fs_hz=self.rate,is_running=owner.is_running,
            channel_colors=owner.channel_colors,_reduce_trace_for_display=owner._reduce_trace_for_display)


class RadioDSP:
    """Demodulation, resampling and optional noise reduction without history."""

    def __init__(self, config, output_rate, *, adaptive_reduction=False):
        self.demod = AMDemodulator(config)
        self.resampler = BufferedAudioResampler(self.demod.output_rate, output_rate)

        self.noise_reducer = AdaptiveNoiseReducer(output_rate) if adaptive_reduction else None

    def process_audio(self, baseband):
        audio = self.resampler.process(baseband)
        return audio if self.noise_reducer is None else self.noise_reducer.process(audio)

    def process(self, samples, first_index=None):
        return self.process_audio(self.demod.process(samples, first_index))


class RadioStream(RadioTimeline):
    def __init__(self, config, output_rate=20000, capacity=200000, *, adaptive_reduction=False):
        super().__init__(output_rate, capacity)
        self.dsp = RadioDSP(config, output_rate, adaptive_reduction=adaptive_reduction)

"""Compare the existing sinc fallback against a private interpolated table."""
from time import perf_counter
import numpy as np
from monitor.v21.radio.am import AMDemodulator, RadioConfig
from monitor.v21.radio.stream import AudioResampler

class ApproximatePhases(AudioResampler):
    def prepare(self):
        self.table_steps = 1024
        self.offsets = np.arange(-self.radius+1,self.radius+1)
        phases = np.linspace(0.,1.,self.table_steps+1)
        self.table = super()._weights(phases[:,None]-self.offsets)

    def _weights(self, distance):
        if not hasattr(self, 'table'):
            return super()._weights(distance)
        phase = (distance[:,self.radius-1] * self.table_steps).clip(0.,self.table_steps-1e-10)
        lower = phase.astype(int)
        fraction = (phase-lower)[:,None]
        base = self.table[lower]
        return base + fraction*(self.table[lower+1]-base)

def main():
    rng=np.random.default_rng(12)
    for adc, output in ((2500000,20000),(2424242,40000),(2222222,40000),(2000000,40000)):
        audio_hz=AMDemodulator(RadioConfig(adc,710000,8000)).output_rate
        expected=AudioResampler(audio_hz,output)
        trial=ApproximatePhases(audio_hz,output)
        if expected.weights is not None:
            print(adc,output,'ya tiene tabla exacta')
            continue
        start=perf_counter();trial.prepare();warmup=(perf_counter()-start)*1000
        n=round(audio_hz*.004)
        t=np.arange(n*400)/audio_hz
        batches=np.array_split(.15*np.sin(2*np.pi*997*t)+.15*np.sin(2*np.pi*3100*t)+.005*rng.normal(size=len(t)),400)
        def run(resampler):
            start=perf_counter()
            y=np.concatenate([resampler.process(batch) for batch in batches])
            return y,(perf_counter()-start)*1000/len(batches)
        a,current=run(expected);b,approx=run(trial)
        assert len(a)==len(b)
        err=np.max(abs(a-b))
        print(adc,output,f'{current:.3f} -> {approx:.3f} ms/bloque, error {err:.2e} V, inicialización {warmup:.1f} ms')


if __name__ == '__main__':
    main()

"""Streaming spectral noise reduction for demodulated mono audio."""
import math

import numpy as np


class AdaptiveNoiseReducer:
    """Bounded overlap-add with a slow-rising noise estimate per FFT bin."""

    def __init__(self, sample_rate):
        self.hop = 128 if sample_rate <= 24000 else 256
        self.window = np.sin(np.pi * (np.arange(2 * self.hop) + .5) / (2 * self.hop))
        self.frame = np.zeros(2 * self.hop)
        self.output = np.zeros(self.hop)
        self.overlap = np.zeros(self.hop)
        self.noise_power = np.zeros(self.hop + 1)
        self.gain = np.ones(self.hop + 1)
        self.position = 0
        self.rise = -math.expm1(-self.hop / sample_rate / 1.5)
        self.fall = -math.expm1(-self.hop / sample_rate / .08)

    def _advance(self):
        spectrum = np.fft.rfft(self.frame * self.window)
        power = np.abs(spectrum) ** 2
        alpha = np.where(power < self.noise_power, self.fall, self.rise)
        self.noise_power += alpha * (power - self.noise_power)
        # Limit attenuation to about 7 dB and smooth frame transitions.
        target = np.sqrt(np.maximum(.2, 1 - 1.4 * self.noise_power / np.maximum(power, 1e-20)))
        self.gain += .3 * (target - self.gain)
        filtered = np.fft.irfft(spectrum * self.gain) * self.window
        self.output[:] = self.overlap + filtered[:self.hop]
        self.overlap[:] = filtered[self.hop:]
        self.frame[:self.hop] = self.frame[self.hop:]

    def process(self, audio):
        # Preserve sample count across uneven input batches. The two-hop
        # delay is 12.8 ms at each of RADIO's 20 and 40 kHz rates.
        result = np.empty(len(audio))
        start = 0
        while start < len(audio):
            end = min(len(audio), start + self.hop - self.position)
            position = self.position + end - start
            result[start:end] = self.output[self.position:position]
            self.frame[self.hop + self.position:self.hop + position] = audio[start:end]
            self.position = position
            if self.position == self.hop:
                self._advance()
                self.position = 0
            start = end
        return result

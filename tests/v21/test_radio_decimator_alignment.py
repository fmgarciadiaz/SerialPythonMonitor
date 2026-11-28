"""Streaming alignment remains identical to the original padded implementation."""
import unittest

import numpy as np
from scipy.signal import upfirdn

from monitor.v21.radio.am import PolyphaseDecimator


class OriginalDecimator(PolyphaseDecimator):
    def process(self, values):
        if not len(values):
            return np.empty(0, dtype=complex)
        combined = np.concatenate((self.history, values))
        origin = self.total - len(self.history)
        padding = origin % self.factor
        if padding:
            combined = np.pad(combined, (padding, 0))
        aligned_origin = origin - padding
        start = (self.total - aligned_origin + self.factor - 1) // self.factor
        stop = (self.total + len(values) - aligned_origin + self.factor - 1) // self.factor
        output = upfirdn(self.taps, combined, down=self.factor)[start:stop]
        if self.mix_step:
            positions = np.arange(start, stop) * self.factor + aligned_origin - self.total
            output *= np.exp(-1j * (self.phase + self.mix_step * positions))
            self.phase = (self.phase + self.mix_step * len(values)) % (2 * np.pi)
        self.history = combined[-len(self.history):].copy()
        self.total += len(values)
        return output


class DecimatorAlignmentTests(unittest.TestCase):
    def test_variable_stream_matches_original(self):
        rng = np.random.default_rng(42)
        for factor in (4, 8):
            for mix_step in (0., .31):
                with self.subTest(factor=factor, mix_step=mix_step):
                    actual = PolyphaseDecimator(factor, mix_step)
                    reference = OriginalDecimator(factor, mix_step)
                    for length in (1, 2, 7, 8, 13, 1023, 1024, 10001, 0, 4, 17) * 3:
                        samples = rng.normal(size=length)
                        if not mix_step:
                            samples = samples + 1j * rng.normal(size=length)
                        np.testing.assert_array_equal(actual.process(samples), reference.process(samples))
                        np.testing.assert_array_equal(actual.history, reference.history)
                        self.assertEqual(actual.phase, reference.phase)
                        self.assertEqual(actual.total, reference.total)


if __name__ == '__main__':
    unittest.main()

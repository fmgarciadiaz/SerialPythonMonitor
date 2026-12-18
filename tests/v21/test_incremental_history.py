import unittest
from unittest.mock import patch

import numpy as np

from monitor.v21.history import SampleHistory
from monitor.v21.scope.incremental_extrema import IncrementalExtrema
from monitor.v21.app import _estimate_frequency_hz, _voltage_statistics


class IncrementalHistoryTest(unittest.TestCase):
    def test_wrapped_measurement_keeps_frequency_stride_and_extrema(self):
        count = 600_001
        sample_rate = 1_000_000
        times = np.arange(count, dtype=float)
        values = np.sin(times * (2 * np.pi / 280_000))
        history, clock = SampleHistory(count), SampleHistory(count)
        split = 300_000
        for ring, data in ((history, values), (clock, times)):
            ring.extend(np.zeros(split))
            ring.extend(data[:split])
            ring.extend(data[split:])
        parts = history.window_parts(0, count)
        self.assertEqual(len(parts), 2)
        self.assertEqual(len(parts[0]) % 2, 1)
        expected = (values.min(), values.max(), values.mean(),
                    np.sqrt(np.dot(values, values) / count))
        np.testing.assert_allclose(_voltage_statistics(parts, count), expected, atol=1e-14)
        reference = _estimate_frequency_hz(values, times, sample_rate, expected[2])
        actual = _estimate_frequency_hz(
            None, None, sample_rate, expected[2], history_window=(history, clock, 0, count))
        self.assertIsNotNone(reference)
        self.assertAlmostEqual(actual, reference, places=12)

    def test_wrapped_history_reads_only_edges_and_preserves_extrema(self):
        data = np.random.default_rng(21).standard_normal(4096)
        history = SampleHistory(3000)
        cache = IncrementalExtrema(16)
        for start in range(0, len(data), 83):
            batch = data[start:start + 83]
            history.extend(batch)
            cache.append(start, batch)

        start, end, pixels = 33, 2890, 44
        absolute = len(data) - len(history) + start
        values = history.window(start, end)
        with patch.object(history, 'window_view', wraps=history.window_view) as read:
            indices = cache.display_history_indices(absolute, history, start, end, pixels)
        np.testing.assert_array_equal(indices, cache.display_indices(absolute, values, pixels))
        self.assertLessEqual(sum(b-a for (a, b), _ in read.call_args_list), 2 * 16 * 4)
        self.assertEqual((indices[0], indices[-1]), (0, len(values)-1))
        self.assertIn(values.argmin(), indices)
        self.assertIn(values.argmax(), indices)

    def test_missing_summaries_allow_full_resolution_fallback(self):
        cache = IncrementalExtrema(16)
        history = SampleHistory(2048)
        history.extend(np.ones(2048))
        cache.append(1900, np.ones(148))
        self.assertIsNone(cache.display_history_indices(0, history, 0, 2048, 16))

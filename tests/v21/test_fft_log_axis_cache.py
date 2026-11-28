import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import numpy as np

from monitor.v21.analysis.spectrum import SpectralDisplay


class LogAxisCacheTest(unittest.TestCase):
    def test_redraw_reuses_axis_and_invalidates_on_source_or_removal(self):
        frequency = np.array([0., 10., 100., 1000.])
        values = np.array([0., 1., 2., 3.])
        owner = SimpleNamespace(_reduce_trace_for_display=lambda x, y, *_: (x, y))
        view = SimpleNamespace(viewRange=lambda: [[0., 3.], [0., 1.]], width=lambda: 200)
        curve = SimpleNamespace(setData=Mock())
        display = SimpleNamespace(
            _fft_trace_cache={0: (owner, frequency, values, {'connect': 'finite'})},
            _fft_log_axes={}, mode=1, log_frequency=SimpleNamespace(isChecked=lambda: True),
            radio_crop_active=lambda _: False,
            plots=[SimpleNamespace(getViewBox=lambda: view)], curves=[curve])
        redraw = lambda: SpectralDisplay._redraw_fft_trace(display, 0)
        original_log10 = np.log10
        with patch('monitor.v21.analysis.spectrum.np.log10', wraps=original_log10) as log10:
            redraw()
            first_axis = display._fft_log_axes[0][1]
            redraw()
            self.assertIs(first_axis, display._fft_log_axes[0][1])
            self.assertEqual(log10.call_count, 1)
            np.testing.assert_allclose(curve.setData.call_args.args[0], frequency[1:])
            np.testing.assert_array_equal(curve.setData.call_args.args[1], values[1:])
            self.assertEqual(curve.setData.call_args.kwargs, {'connect': 'finite'})
            replacement = frequency.copy()
            display._fft_trace_cache[0] = (owner, replacement, values, {})
            redraw()
            self.assertEqual(log10.call_count, 2)
            self.assertIs(display._fft_log_axes[0][0], replacement)
            del display._fft_trace_cache[0]
            redraw()
            self.assertNotIn(0, display._fft_log_axes)


if __name__ == '__main__':
    unittest.main()

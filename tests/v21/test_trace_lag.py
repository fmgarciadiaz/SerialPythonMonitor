from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import numpy as np
from scipy.signal import savgol_filter

from monitor.v21.history import SampleHistory
from monitor.v21.radio.stream import RadioTimeline
from monitor.v21.scope.trace_lag import _mixed_lag, aligned_window, estimate_lag, measure_lag


class TraceLagTest(unittest.TestCase):
    def test_aligned_window_keeps_edge_neighbors_without_bridging_a_gap(self):
        clock = SampleHistory(6)
        clock.extend([0., 50., 100., 300., 350., 400.])
        self.assertEqual(aligned_window(clock, 60, 330, 0, 50), (1, 5, 2, 4))
        self.assertEqual(aligned_window(clock, 140, 250, 0, 50), (3, 3, 3, 3))

    def test_radio_scope_history_preserves_the_volume_of_each_block(self):
        stream = RadioTimeline(20000)
        audio = np.array([1.8, 2.2])
        stream.append(audio, None, scope_levels=(2., .25))
        previous = stream.scope_history('RADIO').window(0, 2)
        stream.append(audio, None, scope_levels=(2., .75))
        np.testing.assert_array_equal(stream.scope_history('RADIO').window(0, 2), previous)
        np.testing.assert_allclose(stream.scope_history('RADIO').window(2, 4), 1.65 + (audio-2.)*.75)
        np.testing.assert_array_equal(stream.series['RADIO'].window(0, 4), np.tile(audio, 2))

    def test_radio_direct_filter_uses_the_same_scope_scale(self):
        stream = RadioTimeline(20000)
        radio = np.array([1.8, 2.2])
        for volume in (.25, .75):
            stream.append(radio, radio, scope_levels=(2., volume), filter_offset=2.)
        np.testing.assert_array_equal(stream.scope_history('RADIO').window(0, 4),
                                      stream.scope_history('FILTER').window(0, 4))
        np.testing.assert_array_equal(stream.series['FILTER'].window(0, 4), np.tile(radio, 2))

    def test_calibration_uses_checked_sources_without_a_rendered_frame(self):
        from monitor.v21.app import SerialMonitorWindow

        clock, samples = [0., 50.], [1., 2.]
        window = SimpleNamespace(
            selected_columns={'CH1': False, 'CH2': True, 'RADIO': True},
            series={'Tiempo (us)': clock, 'CH2': samples}, current_fs_hz=800000,
            radio_stream=SimpleNamespace(rate=20000, series={'Tiempo (us)': clock, 'RADIO': samples}),
            radio_bandwidth=SimpleNamespace(currentData=lambda: 8000),
            applied_configuration=SimpleNamespace(bits=8, rate=800000, channels=2),
            trigger_enabled=False, single_shot_armed=False, is_running=False,
            trace_lag_status=Mock(), _redraw_frozen_trace=Mock(), _fixed_trace_lags={},
        )
        window._trace_lag_context = lambda channels: SerialMonitorWindow._trace_lag_context(window, channels)
        window._trace_lag_key = lambda pair: SerialMonitorWindow._trace_lag_key(window, pair)
        with patch('monitor.v21.app.measure_lag', return_value=1_400_000.) as measure:
            SerialMonitorWindow._calibrate_trace_lag(window)
        measure.assert_called_once_with((clock, samples, 20000), (clock, samples, 800000), mixed=True)
        self.assertEqual(window._fixed_trace_lags, {('CH2', 'RADIO', 8, 800000, 20000, 8000): -1_400_000.})

    def test_mixed_rates_find_delay(self):
        rng = np.random.default_rng(21)
        original = savgol_filter(rng.normal(size=46000), 21, 3)
        original_time = np.arange(len(original)) * 50

        def trace(rate, delay, offset, changing_volume=False):
            times = np.arange(int(rate * 2.1)) * (1e6 / rate)
            clock = SampleHistory(len(times))
            values = SampleHistory(len(times))
            clock.extend(times)
            signal = np.interp(times - delay, original_time, original)
            if changing_volume:
                volume = np.where(times < 1.2e6, .06, .95)
                signal = signal * volume + rng.normal(scale=.003, size=len(times))
                offset = offset + np.where(times < 1.2e6, 0., .04)
            values.extend(offset + signal)
            return clock, values, rate

        radio = trace(20000, 0, 1.65)
        ch2 = trace(400000, 18000, .8, changing_volume=True)
        self.assertAlmostEqual(measure_lag(radio, ch2, mixed=True), 18000, delta=100)
        self.assertAlmostEqual(measure_lag(ch2, radio, mixed=True), -18000, delta=100)

    def test_mixed_rates_find_delay_longer_than_one_second(self):
        rng = np.random.default_rng(23)
        rate, step = 8000, 125
        signal = rng.normal(size=rate * 5)
        delay = 11200
        delayed = np.r_[np.zeros(delay), signal[:-delay]]

        def trace(values):
            times = SampleHistory(len(signal))
            history = SampleHistory(len(signal))
            times.extend(np.arange(len(signal)) * step)
            history.extend(values)
            return times, history, rate

        radio, ch2 = trace(signal), trace(delayed)
        self.assertAlmostEqual(measure_lag(radio, ch2, mixed=True), 1_400_000, delta=125)
        self.assertAlmostEqual(measure_lag(ch2, radio, mixed=True), -1_400_000, delta=125)

    def test_mixed_lag_survives_one_unrelated_section(self):
        rng = np.random.default_rng(22)
        reference = rng.normal(size=12000)
        delay = 1120
        response = np.r_[np.zeros(delay), reference[:-delay]]
        response[8000:] = rng.normal(size=4000)
        self.assertAlmostEqual(_mixed_lag(reference, response, 8000, 2000), delay, delta=.1)
        self.assertIsNone(_mixed_lag(reference, rng.normal(size=12000), 8000, 2000))

    def test_periodic_signal_and_silence_are_ambiguous(self):
        tone = np.sin(np.arange(4096) * 2 * np.pi / 20)
        self.assertIsNone(estimate_lag(tone, np.roll(tone, 7), 128))
        self.assertIsNone(estimate_lag(np.zeros(4096), tone, 128))

    def test_small_delay_on_shared_clock(self):
        a = np.random.default_rng(21).normal(size=4096)
        b = np.r_[0., 0., a[:-2]]
        self.assertAlmostEqual(estimate_lag(a, b, 128), 2, delta=.05)

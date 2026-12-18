import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import numpy as np

from monitor.v21.analysis.spectrum import SpectralDisplay


class LogAxisCacheTest(unittest.TestCase):
    def test_duration_uses_distinct_fft_sizes_for_rf_and_radio(self):
        from PySide6 import QtWidgets
        from monitor.v21.app import SerialMonitorWindow
        from monitor.v21.receiver.unoq_acquisition import Configuration

        qt = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
        with patch('monitor.v21.io.port_discovery.PortDiscovery.start'):
            window = SerialMonitorWindow()
        self.addCleanup(qt.processEvents)
        self.addCleanup(window.close)
        window.applied_configuration = Configuration(8, 800000)
        window.radio_output_rate.setCurrentIndex(window.radio_output_rate.findData(40000))
        display = window.spectral
        display.set_mode(1)
        display.channels[1].setCurrentText('RADIO')
        self.assertEqual(display.fft_duration.currentData(), 25)
        self.assertIn('CH1:', display.fft_duration.currentText())
        self.assertIn('RADIO:', display.fft_duration.currentText())
        for control in (display.fft_duration, display.heatmap_duration):
            option = QtWidgets.QStyleOptionComboBox()
            control.initStyleOption(option)
            self.assertEqual(option.currentText, '25 ms 16k/1k')
            self.assertIn('CH1: 16.384 · RADIO: 1.024', control.currentText())

        domains = {}
        for name, rate, count in (('CH1', 800000, 16384), ('RADIO', 40000, 1024)):
            samples = np.sin(2*np.pi*1000*np.arange(count)/rate)
            source = SimpleNamespace(series={name:samples}, sample_counter=count, sample_numbers=range(count))
            domains[name] = (source, rate)
        display._render_fft_analysis(window, 800000, 16384, True, domains=domains)
        self.assertEqual(len(display.statistics_by_channel['CH1'].frequencies), 8193)
        self.assertEqual(len(display.statistics_by_channel['RADIO'].frequencies), 513)
        self.assertIn('20,48 ms', display.info.text())
        self.assertIn('25,60 ms', display.info.text())
        display.channels[1].setCurrentText('Ninguno')
        display.fft_duration.initStyleOption(option)
        self.assertEqual(option.currentText, '25 ms 16k/–')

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

    def test_fft_scales_follow_the_selected_plot_until_shared(self):
        from PySide6 import QtCore, QtWidgets
        from monitor.v21.app import SerialMonitorWindow

        qt = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
        with patch('monitor.v21.io.port_discovery.PortDiscovery.start'):
            window = SerialMonitorWindow()
        self.addCleanup(qt.processEvents)
        self.addCleanup(window.close)
        display = window.spectral
        display.set_mode(1)
        for combo in display.channels:
            self.assertTrue(combo.itemIcon(combo.findText('Ninguno')).isNull())
            for name in ('CH1', 'CH2', 'FILTER', 'RADIO'):
                self.assertFalse(combo.itemIcon(combo.findText(name)).isNull())

        def set_bounds():
            for index in range(2):
                display._set_view_range(index, 'x', 0, 100)
                display._set_view_range(index, 'y', -10, 10)

        def ranges():
            return [plot.getViewBox().viewRange() for plot in display.plots]

        set_bounds()
        display.channels[1].activated.emit(display.channels[1].currentIndex())
        display.change_view(h_scale=.5, v_scale=.5)
        self.assertEqual(ranges(), [[[0, 100], [-10, 10]], [[25, 75], [-5, 5]]])
        display._select_scale_plot(0)
        self.assertEqual(window.lbl_h_scale.value(), 1.)
        self.assertEqual(display.plots[1].getViewBox().border.style(), QtCore.Qt.PenStyle.NoPen)
        display.lock_axes.setCurrentText("X e Y")
        set_bounds()
        display.change_view(h_scale=.4, v_scale=.4)
        np.testing.assert_allclose(ranges(), [[[30, 70], [-4, 4]]] * 2)
        display.lock_axes.setCurrentText("No")
        set_bounds()
        self.assertEqual(ranges(), [[[0, 100], [-10, 10]], [[25, 75], [-5, 5]]])
        display._select_scale_plot(1)
        self.assertEqual(window.lbl_h_scale.value(), .5)
        self.assertIn('#527b9e', display.channels[1].styleSheet())
        display._select_scale_plot(1, toggle=True)
        self.assertIsNone(display._active_scale_plot[display.mode])
        self.assertEqual(display.lock_axes.currentText(), "No")
        self.assertTrue(all(plot.getViewBox().border.style() == QtCore.Qt.PenStyle.NoPen
                            for plot in display.plots))
        display.change_view(h_scale=.6, v_scale=.6)
        np.testing.assert_allclose(ranges(), [[[20, 80], [-6, 6]]] * 2)
        display._select_scale_plot(1, toggle=True)
        self.assertEqual(ranges(), [[[0, 100], [-10, 10]], [[25, 75], [-5, 5]]])

        display.set_mode(2)
        set_bounds()
        self.assertEqual(display._active_scale_plot[2], 0)
        self.assertEqual(window.lbl_h_scale.value(), 1.)
        display._select_scale_plot(1)
        display.change_view(h_scale=.5, v_scale=.5)
        self.assertEqual(ranges(), [[[0, 100], [-10, 10]], [[25, 75], [-5, 5]]])
        display._select_scale_plot(1, toggle=True)
        display.change_view(h_scale=.8, v_scale=.8)
        np.testing.assert_allclose(ranges(), [[[10, 90], [-8, 8]]] * 2)
        display._select_scale_plot(0)
        frames = display._heatmap_states
        display.lock_axes.setCurrentText("X e Y")
        display.change_view(h_scale=.4, v_scale=.4)
        np.testing.assert_allclose(ranges(), [[[30, 70], [-4, 4]]] * 2)
        self.assertIs(display._heatmap_states, frames)
        display.lock_axes.setCurrentText("No")
        self.assertEqual(ranges(), [[[0, 100], [-10, 10]], [[25, 75], [-5, 5]]])

        for mode in (1, 2):
            with self.subTest(mode=mode):
                display.set_mode(mode)
                display._select_scale_plot(0)
                display.reset_view()
                display._select_scale_plot(1)
                display.reset_view()
                for choice, expected_other in (("X", [[25, 75], [-10, 10]]),
                                              ("Y", [[0, 100], [-5, 5]])):
                    display.lock_axes.setCurrentText(choice)
                    set_bounds()
                    display.change_view(h_scale=.5, v_scale=.5)
                    np.testing.assert_allclose(ranges(), [expected_other, [[25, 75], [-5, 5]]])
                    display.lock_axes.setCurrentText("No")
                    display.reset_view()

        display.set_mode(1)
        display.channels[0].setCurrentText('CH2')
        for source in ('RADIO', 'FILTER'):
            display.channels[1].setCurrentText(source)
            display.lock_axes.setCurrentText('X')
            display.reset_view()
            display._set_view_range(0, 'x', 0, 400000)
            display._set_view_range(1, 'x', 0, 20000)
            np.testing.assert_allclose([r[0] for r in ranges()], [[0, 20000]] * 2)
            display.change_view(h_scale=.5, h_pos=.1)
            np.testing.assert_allclose([r[0] for r in ranges()], [[7000, 17000]] * 2)
            display.lock_axes.setCurrentText('No')
            display._set_view_range(0, 'x', 0, 400000)
            display._set_view_range(1, 'x', 0, 20000)
            np.testing.assert_allclose([r[0] for r in ranges()], [[0, 400000], [0, 20000]])
        display.channels[0].setCurrentText('CH1')
        display.channels[1].setCurrentText('CH2')
        display.set_mode(4)
        window.radio_frequency.setValue(10)
        display.refresh_radio_overlay()
        original_items = tuple(display.radio_overlay_items)
        self.assertTrue(original_items)
        window.radio_frequency.setValue(11)
        display.refresh_radio_overlay()
        self.assertEqual(tuple(display.radio_overlay_items), original_items)
        display.set_mode(2)
        self.assertFalse(display.radio_overlay_items)

        from monitor.v21.history import SampleHistory
        samples = SampleHistory(64000)
        clock = SampleHistory(64000)
        indexes = SampleHistory(64000)
        source = SimpleNamespace(current_fs_hz=48000, sample_counter=0,
                                 series={'CH1': samples, 'Tiempo (us)': clock},
                                 sample_numbers=indexes)

        def append(count, discontinuity=False):
            n = np.arange(source.sample_counter, source.sample_counter+count)
            values = np.sin(n*.03)
            if discontinuity:
                values[-1] = np.nan
            samples.extend(values)
            clock.extend(n * (1e6/48000))
            indexes.extend(n)
            source.sample_counter += count

        display.channels[1].setCurrentText('Ninguno')
        display.seconds.setValue(2)
        display.change_view(h_scale=2, h_pos=1, v_scale=2, v_pos=1)
        append(1600)
        display._render_heatmaps(source, 256)
        self.assertEqual(display.images[0].image.shape[1], 1)
        self.assertEqual(display.view_settings()['h_pos'], 0)
        self.assertEqual(display.view_settings()['v_pos'], 0)
        append(30*1600)
        display._render_heatmaps(source, 256)
        display._render_heatmaps(source, 256)
        raster = display.images[0].image
        self.assertEqual(raster.shape[1], 31)
        self.assertTrue(np.isfinite(raster).all())
        append(1600, discontinuity=True)
        display._render_heatmaps(source, 256)
        self.assertTrue(np.isnan(display.images[0].image[:, -1]).all())
        self.assertTrue(np.isfinite(display.images[0].image[:, :-1]).all())


if __name__ == '__main__':
    unittest.main()

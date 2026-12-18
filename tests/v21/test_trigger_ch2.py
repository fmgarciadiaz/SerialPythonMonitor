import os
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
import unittest
from unittest.mock import patch
import numpy as np
from PySide6 import QtWidgets
from monitor.v21.app import SerialMonitorWindow
from monitor.v21.radio.stream import RadioTimeline
from monitor.v21.receiver.unoq_acquisition import Configuration


class TriggerCh2Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.qt=QtWidgets.QApplication.instance() or QtWidgets.QApplication([])

    def setUp(self):
        with patch('monitor.v21.io.port_discovery.PortDiscovery.start'):self.w=SerialMonitorWindow()
        self.w.render_timer.stop();self.w._fps_timer.stop()

    def tearDown(self):self.w.close();self.qt.processEvents()

    def signal(self,count,hpos=0):
        w=self.w;w.on_headers_detected(['CH1','CH2'])
        w.sample_counter=count;w.sample_numbers.extend(np.arange(count))
        w.series['Tiempo (us)'].extend(np.arange(count)*25.)
        w.series['CH1'].extend(np.full(count,.5))
        w.series['CH2'].extend(np.where(np.arange(count)%20<10,1.,2.3))
        w.current_dt_us=25.;w.h_scale=9000;w.h_pos=hpos
        w.selected_columns={name:name in ('CH1','CH2') for name in w.known_columns}
        w.trigger_source_combo.setCurrentText('CH2')
        w.trigger_checkbox.setChecked(True)

    def test_trigger_is_above_traces_and_cursor_overlays(self):
        self.signal(20000)
        self.w.render_frame()
        self.assertGreater(self.w.trigger_line.zValue(),200)
        self.assertGreater(self.w.trigger_t_marker.zValue(),200)
        self.assertTrue(self.w.trigger_line.isVisible())

    def test_ch2_triggers_both_edges_while_ch1_is_flat(self):
        self.signal(20000)
        for edge in ('Ascendente','Descendente'):
            self.w.trigger_edge_combo.setCurrentText(edge)
            self.w.render_frame()
            self.assertIsNotNone(self.w.frozen_frame)
            self.assertIn('Disparo (CH2',self.w.trigger_status_label.text())
            values=self.w.frozen_frame[1]['CH2'];pre=900
            if edge=='Ascendente':self.assertLess(values[pre-1],values[pre])
            else:self.assertGreater(values[pre-1],values[pre])

    def test_ch2_zero_pretrigger_does_not_read_negative_history(self):
        self.signal(10000,hpos=1000)
        self.w.render_frame()
        self.assertIsNotNone(self.w.frozen_frame)
        self.assertIn('Disparo (CH2',self.w.trigger_status_label.text())

    def test_single_waits_for_a_new_edge_after_arming(self):
        self.signal(20000)
        w = self.w
        w.arm_single_shot()
        w.render_frame()
        self.assertTrue(w.single_shot_armed)
        self.assertFalse(w.trigger_t_marker.isVisible())
        indices = np.arange(20000, 30000)
        w.sample_counter = 30000
        w.sample_numbers.extend(indices)
        w.series['Tiempo (us)'].extend(indices * 25.)
        w.series['CH1'].extend(np.full(len(indices), .5))
        w.series['CH2'].extend(np.where(indices < 20100, 1., 2.3))
        w.render_frame()
        self.assertFalse(w.single_shot_armed)
        self.assertFalse(w.is_running)
        self.assertIn('Disparo (CH2', w.trigger_status_label.text())

    def test_normal_waits_and_auto_rolls_without_trigger_marker(self):
        self.signal(20000)
        w = self.w
        w.trigger_level = 3.1
        w.on_trigger_mode_changed('Normal')
        w.render_frame()
        self.assertIn('Esperando', w.trigger_status_label.text())
        self.assertFalse(w.trigger_t_marker.isVisible())
        w.on_trigger_mode_changed('Auto')
        w.render_frame()
        self.assertIn('Auto', w.trigger_status_label.text())
        self.assertFalse(w.trigger_t_marker.isVisible())
        self.assertEqual(w._last_display_frame[0][0], 0)

    def test_mixed_lag_fills_the_window_even_when_lag_is_longer(self):
        self.signal(20000)
        w = self.w
        w.trigger_checkbox.setChecked(False)
        w.applied_configuration = Configuration(8, 40000)
        w.h_scale = 400
        w.radio_stream = RadioTimeline(20000)
        w.radio_stream.append(np.full(10000, 1.65), None)
        w.chk_trace_lag.setChecked(True)
        channels = ['CH2', 'RADIO']
        _, _, key, sign = w._trace_lag_context(channels)
        for delay in (-150_000, 150_000):
            with self.subTest(delay=delay):
                w._fixed_trace_lags[key] = sign * delay
                w._render_mixed_temporal(channels, {'RADIO'})
                x, _, _ = w._visible_display_frame
                for channel in channels:
                    self.assertLessEqual(abs(x[channel][0]), 50)
                    self.assertGreaterEqual(x[channel][-1], 9950)

    def test_radio_head_stays_put_when_ch2_is_toggled(self):
        self.signal(20000)
        w = self.w
        w.trigger_checkbox.setChecked(False)
        w.applied_configuration = Configuration(8, 40000)
        w.h_scale = 4000
        w.radio_stream = RadioTimeline(20000)
        w.radio_stream.append(np.arange(10000, dtype=float), None)
        w.chk_trace_lag.setChecked(True)
        key = w._trace_lag_key(('CH2', 'RADIO'))
        w._fixed_trace_lags[key] = -150_000.
        w._render_mixed_temporal(['RADIO'], {'RADIO'})
        reference = w._last_display_frame
        for channels in (['RADIO', 'CH2'], ['CH1', 'CH2', 'RADIO'], ['RADIO']):
            w._render_mixed_temporal(channels, {'RADIO'})
            x, y, _ = w._last_display_frame
            np.testing.assert_array_equal(x['RADIO'], reference[0]['RADIO'])
            np.testing.assert_array_equal(y['RADIO'], reference[1]['RADIO'])

    def test_radio_with_partial_history_draws_from_the_live_edge(self):
        self.signal(20000)
        w = self.w
        w.trigger_checkbox.setChecked(False)
        w.applied_configuration = Configuration(8, 40000)
        w.h_scale = 4000
        w.radio_stream = RadioTimeline(20000)
        w.radio_stream.append(np.ones(500), None, first_time_us=200_000.)
        w._render_mixed_temporal(['RADIO'], {'RADIO'})
        x = w._last_display_frame[0]['RADIO']
        self.assertGreater(x[0], 70_000.)
        self.assertAlmostEqual(x[-1], 100_000.)
        w.radio_stream.append(np.ones(500), None, first_time_us=225_000.)
        w._render_mixed_temporal(['RADIO'], {'RADIO'})
        x = w._last_display_frame[0]['RADIO']
        self.assertLess(x[0], 60_000.)
        self.assertAlmostEqual(x[-1], 100_000.)

    def test_temporal_scale_stays_in_seconds_through_channel_changes(self):
        self.signal(80000)
        w = self.w
        w.trigger_checkbox.setChecked(False)
        w.applied_configuration = Configuration(8, 40000)
        w.on_h_scale_changed(50000)
        w.radio_stream = RadioTimeline(20000)
        w.radio_stream.append(np.full(40000, 1.65), None, first_time_us=13.)
        for channels in (['RADIO'], ['CH2', 'RADIO'], ['CH1', 'CH2', 'RADIO'], ['CH1', 'CH2'], ['RADIO']):
            with self.subTest(channels=channels):
                w.selected_columns = dict.fromkeys(channels, True)
                w.render_frame(force=True)
                axis = w.plot_widget.getAxis('bottom')
                xmin, xmax = w.plot_widget.getViewBox().viewRange()[0]
                self.assertEqual(axis.labelUnits, 's')
                self.assertAlmostEqual(xmin, 0.)
                self.assertAlmostEqual(xmax, 1_250_000.)
                if 'RADIO' in channels:
                    xs, _, _ = w._last_display_frame
                    self.assertLessEqual(xs['RADIO'][0], 0.)
                    self.assertGreaterEqual(xs['RADIO'][-1], xmax - 50)

    def test_single_channel_ignores_stale_ch2_selection(self):
        w = self.w
        w.applied_configuration = Configuration(8, 2500000)
        w.trigger_checkbox.setChecked(False)
        w.selected_columns = {'CH2': True, 'RADIO': True}
        with patch.object(w, '_render_mixed_temporal') as render:
            w.render_frame(force=True)
        render.assert_called_once_with(['RADIO'], {'RADIO'})

    def test_dense_missing_run_remains_a_small_gap(self):
        x = np.arange(300000, dtype=float)
        y = np.full(x.shape, np.nan)
        _, empty = self.w._reduce_trace_for_display(x, y, 0., x[-1], 300)
        self.assertEqual(len(empty), 0)
        y[:2000] = 1.
        y[-2000:] = 2.
        _, reduced = self.w._reduce_trace_for_display(x, y, 0., x[-1], 300)
        self.assertLess(len(reduced), 50)
        self.assertTrue(np.isnan(reduced).any())
        self.assertEqual((reduced[0], reduced[-1]), (1., 2.))

    def test_hidden_trigger_channel_still_selects_the_mixed_timebase(self):
        self.signal(20000)
        w = self.w
        w.selected_columns = {'RADIO': True}
        with patch.object(w, '_render_mixed_temporal') as render:
            w.render_frame(force=True)
        render.assert_called_once_with(['RADIO'], {'RADIO'})


if __name__=='__main__':unittest.main()

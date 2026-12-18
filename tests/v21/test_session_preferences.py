import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PySide6 import QtCore, QtWidgets
from monitor.v21.app import SerialMonitorWindow
from monitor.v21.receiver.unoq_acquisition import Configuration
from monitor.v21.ui.session_preferences import SESSION, restore


class SessionPreferencesTest(unittest.TestCase):
    def test_clean_close_restores_and_consumes_settings(self):
        app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
        with tempfile.TemporaryDirectory() as directory, patch('monitor.v21.io.port_discovery.PortDiscovery.start'):
            settings = QtCore.QSettings(str(Path(directory)/'test.ini'), QtCore.QSettings.Format.IniFormat)
            first = SerialMonitorWindow()
            first._session_settings = settings
            first.config_bits_combo.setCurrentIndex(first.config_bits_combo.findData(8))
            first.config_rate_combo.setCurrentIndex(first.config_rate_combo.findData(800000))
            first._sync_radio_input_controls(Configuration(8, 800000))
            first.radio_frequency.setValue(260)
            first.spectral.set_mode(1)
            first.spectral.channels[1].setCurrentText('RADIO')
            first.spectral.lock_axes.setCurrentText('X')
            first.spectral.change_view(h_scale=.5)
            first.trigger_filter_tabs.setCurrentWidget(first.radio_panel)
            first.generator_mode.setCurrentIndex(7)
            first.radio_output_panel.volume.setValue(75)
            calibration = ('CH2', 'RADIO', 8, 800000, 20000, 8000)
            first._fixed_trace_lags[calibration] = -1_400_000.
            first.chk_trace_lag.setChecked(True)
            first.close()
            self.assertTrue(settings.contains(SESSION))

            resumed = SerialMonitorWindow()
            self.assertTrue(restore(resumed, settings))
            self.assertEqual(resumed.config_rate_combo.currentData(), 800000)
            self.assertEqual(resumed.radio_frequency.value(), 260)
            self.assertEqual(resumed.spectral.channels[1].currentText(), 'RADIO')
            self.assertEqual(resumed.spectral.view_settings()['h_scale'], .5)
            self.assertIs(resumed.trigger_filter_tabs.currentWidget(), resumed.radio_panel)
            self.assertEqual(resumed.radio_output_panel.volume.value(), 75)
            self.assertEqual(resumed._fixed_trace_lags, {calibration: -1_400_000.})
            self.assertTrue(resumed.chk_trace_lag.isChecked())
            self.assertFalse(resumed.radio_enabled.isChecked())
            self.assertIsNone(resumed.serial_worker)
            self.assertFalse(settings.contains(SESSION))

            fresh = SerialMonitorWindow()
            self.assertFalse(restore(fresh, settings))
            self.assertEqual(fresh.config_rate_combo.currentData(), 40000)
            self.assertEqual(fresh.spectral.mode, 0)
            self.assertFalse(fresh.chk_trace_lag.isChecked())
            self.assertEqual(fresh._fixed_trace_lags, {})
            resumed.close()
            fresh.close()
            app.processEvents()

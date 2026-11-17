import unittest
from types import SimpleNamespace
from monitor.v20 import app,radio_output,radio_output_panel
from monitor.v20.receiver.unoq_acquisition import Configuration,RATES,experimental_adc8,experimental_2m
from monitor.v20.rate_catalog import catalog_rates,label


class Experimental22Tests(unittest.TestCase):
    def test_exact_integrated_tuple_is_visible_and_audio_enabled(self):
        c=Configuration(8,2222222)
        self.assertEqual((c.period,c.node_pairs,c.channels,c._native['queue_slots']),(72,3488,1,16))
        self.assertTrue(experimental_adc8(c));self.assertFalse(experimental_2m(c))
        self.assertIn(c.rate,RATES);self.assertIn(c.rate,catalog_rates(8));self.assertTrue(app._configuration_supported(8,c.rate))
        self.assertNotIn('EXPERIMENTAL',label(c,str));self.assertFalse(c._native['headroom'])
        self.assertIsNone(radio_output.acquisition_error(c))
        self.assertEqual(radio_output_panel.radio_poll_interval(SimpleNamespace(poll_interval=.04),c,40000,'RADIO'),.04)
        self.assertFalse(app._configuration_supported(8,2191780));self.assertFalse(app._configuration_supported(10,c.rate))
        self.assertFalse(app._configuration_supported(8,2051282))
        for key,value in (('experimental_visible',False),('queue_slots',8),('node_pairs',3456),('integration_pending',True)):
            p=dict(c._native,**{key:value})
            altered=SimpleNamespace(bits=8,channels=1,rate=c.rate,period=p['ticks'],node_pairs=p['node_pairs'],_native=p)
            self.assertFalse(experimental_adc8(altered))

    def test_selector_shows_rate_without_badge_with_exact_help(self):
        from unittest.mock import patch
        from PySide6 import QtWidgets,QtCore
        qt=QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
        with patch.object(app.SerialMonitorWindow,'refresh_ports'):window=app.SerialMonitorWindow()
        try:
            self.assertEqual(window.config_rate_combo.currentData(),40000)
            window.config_bits_combo.setCurrentIndex(window.config_bits_combo.findData(8));window._destination_changed()
            i=window.config_rate_combo.findData(2222222);self.assertGreaterEqual(i,0)
            self.assertTrue(window.config_rate_combo.model().item(i).isEnabled())
            self.assertFalse(window.config_rate_combo.view().isRowHidden(i))
            self.assertNotIn('EXPERIMENTAL',window.config_rate_combo.itemText(i))
            tip=window.config_rate_combo.itemData(i,QtCore.Qt.ItemDataRole.ToolTipRole)
            self.assertIn('5,30',tip);self.assertIn('2.222.222,222',tip)
            self.assertGreaterEqual(window.radio_bandwidth.findData(17000),0);self.assertGreaterEqual(window.radio_bandwidth.findData(20000),0)
            window.config_bits_combo.setCurrentIndex(window.config_bits_combo.findData(10));window._destination_changed()
            self.assertFalse(window.config_rate_combo.model().item(i).isEnabled())
        finally:
            window.render_timer.stop();window.close();window.deleteLater();qt.processEvents()

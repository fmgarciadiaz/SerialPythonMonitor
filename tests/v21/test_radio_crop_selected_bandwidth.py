import unittest
import os
os.environ.setdefault('PYQTGRAPH_QT_LIB','PySide6')
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
import numpy as np
from monitor.v21.radio.fft_crop import columns,crop_arrays,frequency_at


class RadioCropBandwidthTest(unittest.TestCase):
    def test_selected_bandwidth_overrides_scan_suggestion(self):
        candidate=[{'frequency':500000,'suggested_bandwidth':8000}]
        frequencies=np.arange(480000,520001,100,dtype=float)
        for width in (8000,10000,15000,17000,20000):
            layout=columns(candidate,1600000,width)
            self.assertEqual(layout[0].bandwidth,width)
            self.assertEqual(frequency_at(layout,0),500000-width/2)
            self.assertEqual(frequency_at(layout,1),500000+width/2)
            x,y=crop_arrays(frequencies,frequencies,layout)
            np.testing.assert_array_equal(y[np.isfinite(y)],
                frequencies[(frequencies>=500000-width/2)&(frequencies<=500000+width/2)])

    def test_undersampling_inverts_alias_but_keeps_selected_rf_width(self):
        layout=columns([{'frequency':1100000,'suggested_bandwidth':8000}],1600000,15000,True)
        self.assertEqual(layout[0].bandwidth,15000)
        self.assertEqual(layout[0].direction,-1)
        self.assertEqual(frequency_at(layout,0),1092500)
        self.assertEqual(frequency_at(layout,1),1107500)

    def test_switching_bandwidth_keeps_detected_stations(self):
        from unittest.mock import patch
        from PySide6 import QtWidgets
        from monitor.v21.app import SerialMonitorWindow
        from monitor.v21.receiver.unoq_acquisition import Configuration
        app=QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
        with patch('monitor.v21.io.port_discovery.PortDiscovery.start'):w=SerialMonitorWindow()
        try:
            w.applied_configuration=Configuration(8,1600000)
            w.radio_candidates=[{'frequency':500000,'suggested_bandwidth':8000}]
            w.radio_bandwidth.setCurrentIndex(w.radio_bandwidth.findData(15000))
            self.assertEqual(len(w.radio_candidates),1)
            layout=w.spectral.radio_crop_columns()
            self.assertEqual(layout[0].bandwidth,15000)
        finally:w.close();app.processEvents()


if __name__=='__main__':unittest.main()

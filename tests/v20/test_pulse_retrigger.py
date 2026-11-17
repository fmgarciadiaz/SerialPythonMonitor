"""Whole-ms pulse mitigation retains requested widths and explicit triggers."""
import os
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
os.environ.setdefault('PYQTGRAPH_QT_LIB','PySide6')
import time
import unittest
from unittest.mock import Mock,patch
from PySide6 import QtWidgets
from monitor.v20 import app as mod

class PulseRetriggerTests(unittest.TestCase):
    def test_whole_ms_and_fine_widths_and_repeated_clicks(self):
        qt=QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
        with patch.object(mod,'usb_devices',return_value=[]),patch.object(mod.list_ports,'comports',return_value=[]):
            w=mod.SerialMonitorWindow()
            try:
                end=time.monotonic()+2
                while not w.refresh_button.isEnabled() and time.monotonic()<end:
                    qt.processEvents();time.sleep(.002)
                w.render_timer.stop();w._pulse_us_capable=True
                w.generator_mode.setCurrentIndex(3)
                for requested,duration,unit in [(1000,1,0),(10000,10,0),(100,100,1),(1250,1250,1),(65535,65535,1)]:
                    w.generator_duration.setValue(requested)
                    c=w._generator_config()
                    self.assertEqual((c.wave,c.enabled,c.duration,c.duration_us),(4,1,duration,unit))
                w.generator_duration.setValue(1000)
                worker=Mock();w.serial_worker=worker;w.generator_restart.setEnabled(True)
                for _ in range(5):w.generator_restart.click()
                self.assertEqual(worker.request_generator.call_count,5)
                self.assertTrue(all(call.args[0].duration==1 and call.args[0].duration_us==0 for call in worker.request_generator.call_args_list))
            finally:
                w.serial_worker=None;w.close()

if __name__=='__main__':unittest.main()

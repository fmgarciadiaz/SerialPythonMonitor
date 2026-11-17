import os
os.environ.setdefault('PYQTGRAPH_QT_LIB','PySide6')
import unittest
from types import SimpleNamespace
from unittest.mock import Mock
from monitor.v20.app import SerialMonitorWindow

class RenderLifecycleTests(unittest.TestCase):
    def owner(self,**changes):
        d=dict(_close_pending=False,isVisible=lambda:False,single_shot_armed=False,
            windowHandle=lambda:None,serial_worker=None,render_frame=Mock(),
            spectral=SimpleNamespace(mode=1,render=Mock()),_note_gui_callback=Mock())
        d.update(changes);return SimpleNamespace(**d)
    def test_hidden_or_closing_windows_skip_preparation(self):
        for changes in ({},{'_close_pending':True,'isVisible':lambda:True}):
            owner=self.owner(**changes);SerialMonitorWindow._render_with_diagnostics(owner)
            owner.render_frame.assert_not_called();owner.spectral.render.assert_not_called()
    def test_unexpected_native_handle_is_not_treated_as_a_window(self):
        owner=self.owner(isVisible=lambda:True,windowHandle=lambda:object())
        SerialMonitorWindow._render_with_diagnostics(owner);owner.render_frame.assert_not_called()
    def test_single_still_captures_when_hidden(self):
        owner=self.owner(single_shot_armed=True)
        SerialMonitorWindow._render_with_diagnostics(owner)
        owner.render_frame.assert_called_once();owner.spectral.render.assert_called_once()

if __name__=='__main__':unittest.main()

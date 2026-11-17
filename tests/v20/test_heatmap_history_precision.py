import os
os.environ.setdefault('PYQTGRAPH_QT_LIB','PySide6')
import unittest
from types import SimpleNamespace
from unittest.mock import Mock
import numpy as np
from monitor.v20.history import SampleHistory
from monitor.v20.spectrum import SpectralDisplay,_amplitudes,WINDOWS

class HeatmapStorageTests(unittest.TestCase):
    def test_history_uses_final_raster_precision_without_changing_pixels(self):
        for scale in (0,1):
            n=256;fs=40000.;data=1.65+.7*np.sin(np.arange(512)*.3)
            history=SampleHistory(1024);history.extend(data)
            clock=SampleHistory(1024);clock.extend(np.arange(512)*25.)
            numbers=SampleHistory(1024);numbers.extend(np.arange(512))
            owner=SimpleNamespace(series={'CH1':history,'Tiempo (us)':clock},sample_numbers=numbers,sample_counter=512,current_fs_hz=fs)
            image=Mock();d=SimpleNamespace(channels=[SimpleNamespace(currentText=lambda:'CH1')],
                window=SimpleNamespace(currentText=lambda:'Hann'),remove_dc=SimpleNamespace(isChecked=lambda:True),
                scale=SimpleNamespace(currentIndex=lambda:scale,currentText=lambda:'dBFS' if scale==0 else 'V'),
                seconds=SimpleNamespace(value=lambda:1),overlap=SimpleNamespace(currentIndex=lambda:0),
                log_frequency=SimpleNamespace(isChecked=lambda:False),images=[image],bars=[Mock()],_set_view_range=Mock(),info=Mock())
            SpectralDisplay._render_heatmaps(d,owner,n)
            stored=d._heatmap_states[0]['frames'][-1][1]
            self.assertEqual(stored.dtype,np.float32)
            expected=_amplitudes(data[-n:],WINDOWS['Hann'](n),True)
            if scale==0:expected=20*np.log10(np.maximum(expected,1e-12))
            expected=expected.astype(np.float32)
            np.testing.assert_array_equal(stored,expected)
            raster=image.setImage.call_args.args[0]
            np.testing.assert_array_equal(raster[:,-1],expected)

if __name__=='__main__':unittest.main()

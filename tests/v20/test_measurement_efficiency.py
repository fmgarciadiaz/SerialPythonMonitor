"""Numeric and work-avoidance contracts for live measurements."""
import os
os.environ.setdefault('PYQTGRAPH_QT_LIB','PySide6')
import unittest,time
from types import SimpleNamespace
from unittest.mock import Mock
import numpy as np
from monitor.v20.app import _estimate_frequency_hz,SerialMonitorWindow

class MeasurementEfficiencyTests(unittest.TestCase):
    def test_many_noise_crossings_match_full_interpolation(self):
        rate=2222222;values=np.random.default_rng(231).normal(size=900000)
        mean=float(values.mean());span=min(len(values),max(131072,min(524288,int(rate*.25))))
        recent=values[-span:];crossings=np.flatnonzero((recent[:-1]<mean)&(recent[1:]>=mean))+1
        left=crossings-1;fraction=(mean-recent[left])/(recent[crossings]-recent[left])
        positions=left+fraction
        expected=rate*(len(crossings)-1)/(positions[-1]-positions[0])
        self.assertAlmostEqual(_estimate_frequency_hz(values,None,rate,mean),expected,places=8)

    def test_crossing_interpolation_matches_reference_with_nonuniform_times(self):
        rate=40000
        for n in (80000,600000):
            i=np.arange(n);times=i*25.+.1*np.sin(i*.01)
            values=1.2+.7*np.sin(2*np.pi*1234.5*times/1e6)
            mean=float(values.mean());span=min(n,max(131072,min(524288,int(rate*.25))))
            recent=values[-span:];crossings=np.flatnonzero((recent[:-1]<mean)&(recent[1:]>=mean))+1
            left=crossings-1;positions=left+(mean-recent[left])/(recent[crossings]-recent[left])
            ct=np.interp(positions,np.arange(span),times[-span:])
            expected=1e6*(len(crossings)-1)/(ct[-1]-ct[0])
            self.assertAlmostEqual(_estimate_frequency_hz(values,times,rate,mean),expected,places=8)
    def test_audio_history_not_copied_before_measurement_deadline(self):
        history=Mock();clock=Mock()
        owner=SimpleNamespace(spectral=SimpleNamespace(mode=0),active_meas_channel='RADIO',
            _is_audio_channel=lambda name:True,_last_measurement_update=time.perf_counter(),
            radio_stream=SimpleNamespace(counter=100,sample_numbers=list(range(100)),
                series={'RADIO':history,'Tiempo (us)':clock},rate=20000),h_scale=100)
        SerialMonitorWindow._update_live_measurements(owner,{},['RADIO'])
        history.window.assert_not_called();clock.window.assert_not_called()

if __name__=='__main__':unittest.main()

"""Audio grouping changes publication chunks, never samples or RF validation."""
import unittest
import numpy as np
from monitor.v21.radio.stream import AudioResampler,BufferedAudioResampler

class AudioBatchTests(unittest.TestCase):
    def test_outputs_grid_and_bounds_match_reference(self):
        rng=np.random.default_rng(6)
        for source,target in ((5000000/67,40000),(5000000/67,20000),
                (20000000/67,40000),(48000,40000),(20000,40000),(40000,20000),
                (np.sqrt(2)*20000,20000)):
            reference=AudioResampler(source,target);batched=BufferedAudioResampler(source,target)
            expected=[];actual=[];received=0
            for n in (0,1,27,28,872,7,1024,8192,0,3,109,31)*5:
                values=rng.normal(size=n);received+=n
                expected.append(reference.process(values));actual.append(batched.process(values))
                self.assertLess(batched.pending_input_count,batched.minimum_input)
                self.assertEqual(batched.total+batched.pending_input_count,received)
            actual.append(batched.flush())
            np.testing.assert_array_equal(np.concatenate(actual),np.concatenate(expected))
            self.assertEqual((batched.output_count,batched.total,batched.origin),
                             (reference.output_count,reference.total,reference.origin))
            self.assertEqual(len(batched.flush()),0)
    def test_pending_input_is_owned(self):
        values=np.linspace(-1,1,100)
        reference=AudioResampler(40000,20000);expected=reference.process(values.copy())
        batched=BufferedAudioResampler(40000,20000)
        self.assertEqual(len(batched.process(values)),0)
        values[:]=1000
        np.testing.assert_array_equal(batched.flush(),expected)
        self.assertEqual(batched.pending_input_count,0)

    def test_processor_keeps_audio_timestamps_and_samples(self):
        from types import SimpleNamespace
        from monitor.v21.dsp.processing import BatchProcessor,ProcessingSettings
        from monitor.v21.receiver.unoq_acquisition import Configuration
        from monitor.v21.radio.am import AMDemodulator,RadioConfig
        config=Configuration(8,2388059);processor=BatchProcessor()
        settings=ProcessingSettings(acquisition=config,radio_enabled=True,
            radio_frequency=710000,audio_rate=40000,radio_bandwidth=12000,
            radio_gain=2.,radio_offset=1.65)
        reference_demod=AMDemodulator(RadioConfig(config.actual_rate,710000,12000))
        reference=AudioResampler(reference_demod.output_rate,40000)
        old=[];actual=[];count=0;empty=0
        for index in range(0,872*80,872):
            samples=np.arange(index,index+872)
            time=samples/config.actual_rate
            signal=(1+.5*np.sin(2*np.pi*1000*time))*np.cos(2*np.pi*710000*time)
            old.append(reference.process(reference_demod.process(signal,index))*2+1.65)
            batch=SimpleNamespace(acquisition=config,columns={'CH1':signal,
                'Muestra':samples,'Tiempo (us)':time*1e6})
            result=processor.process(batch,settings).processing
            audio=result['audio']
            if audio is None:empty+=1;continue
            self.assertAlmostEqual(result['audio_first_time_us'],count*25.,places=8)
            count+=len(audio);actual.append(audio)
        self.assertGreater(empty,0)
        np.testing.assert_array_equal(np.concatenate(actual),np.concatenate(old)[:count])

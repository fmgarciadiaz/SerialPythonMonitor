import unittest
import numpy as np
from experiments.v20.audio_polyphase.prototype import RationalSincKernel
from monitor.v20.radio_stream import AudioResampler


class PolyphaseTests(unittest.TestCase):
    def test_partitioned_equivalence(self):
        rng=np.random.default_rng(718)
        for ticks in (67,104,134,148):
            for rate in (40000,48000):
                for kind in ('random','impulse','sine'):
                    with self.subTest(ticks=ticks,rate=rate,kind=kind):
                        reference=AudioResampler(5_000_000/ticks,rate)
                        kernel=RationalSincKernel(reference.weights,reference.numerator,reference.denominator,reference.radius)
                        values=(rng.standard_normal(1600) if kind=='random' else
                                np.r_[1.,np.zeros(1599)] if kind=='impulse' else
                                np.sin(np.arange(1600)*.19))
                        original=values.copy();origin=total=output_count=0;buffer=np.empty(0);outputs=[];expected=[]
                        position=0
                        for size in (1,31,99,7,333,3,512,614):
                            block=values[position:position+size];position+=len(block)
                            buffer=np.concatenate((buffer,block));total+=len(block)
                            stop=max(0,((total-64)*reference.denominator+reference.numerator-1)//reference.numerator)
                            before=buffer.copy()
                            outputs.append(kernel.process(buffer,origin,output_count,max(stop,output_count)))
                            np.testing.assert_array_equal(buffer,before)
                            expected.append(reference.process(block))
                            if stop>output_count:
                                output_count=stop
                                keep=max(origin,stop*reference.numerator//reference.denominator-64)
                                buffer=buffer[keep-origin:];origin=keep
                        np.testing.assert_array_equal(values,original)
                        actual=np.concatenate(outputs);want=np.concatenate(expected)
                        self.assertEqual(len(actual),len(want))
                        np.testing.assert_allclose(actual,want,rtol=1e-12,atol=1e-12)

    def test_reject_invalid_geometry_and_history(self):
        with self.assertRaises(ValueError):RationalSincKernel(np.zeros((1,2)),1025,1,1)
        kernel=RationalSincKernel(np.ones((2,4)),3,2,2)
        with self.assertRaises(ValueError):kernel.process(np.ones(4),2,0,1)
        with self.assertRaises(ValueError):kernel.process(np.ones(4),0,0,3)

if __name__=='__main__':unittest.main()

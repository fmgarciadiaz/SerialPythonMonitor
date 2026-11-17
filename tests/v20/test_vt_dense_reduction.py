import os
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
import unittest
import numpy as np
from monitor.v20.temporal_raster import reduce_dense_trace

class DenseReductionTests(unittest.TestCase):
    def test_square_extrema_and_order(self):
        for n in (40000, 2_000_000):
            x=np.arange(n)*25.;y=np.where(np.arange(n)%20<10,1.,-1.)
            for low,high in ((0.,x[-1]),(x[n//3],x[n//3]+100000.)):
                result=reduce_dense_trace(x,y,low,high,400,True,True,25.)
                self.assertIsNotNone(result)
                rx,ry=result
                self.assertLessEqual(len(rx),1610)
                self.assertEqual((ry.min(),ry.max()),(-1.,1.))
                self.assertTrue(np.all(np.diff(rx)>0))
                self.assertTrue(np.array_equal(ry,y[(rx/25).astype(int)]))

    def test_fallback_preserves_nan_gap_and_zoom(self):
        x=np.arange(100000)*25.;y=np.ones(len(x))
        y[50000]=np.nan
        self.assertIsNone(reduce_dense_trace(x,y,0,x[-1],400,True,True,25.))
        y[50000]=1.;x[50000:]+=10000
        self.assertIsNone(reduce_dense_trace(x,y,0,x[-1],400,True,True,25.))
        x=np.arange(1000)*25.
        self.assertIsNone(reduce_dense_trace(x,np.ones(len(x)),0,x[-1],400,True,True,25.))

    def test_small_clock_discontinuity_on_either_side_falls_back(self):
        for offset in (-.001,.001):
            x=np.arange(10000)*25.;x[5000:]+=offset
            self.assertIsNone(reduce_dense_trace(x,np.ones(len(x)),0,x[-1],400,True,True,25.))

if __name__=='__main__':unittest.main()

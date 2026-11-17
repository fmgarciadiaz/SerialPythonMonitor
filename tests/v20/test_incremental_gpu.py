import unittest
import numpy as np
from monitor.v20.incremental_extrema import IncrementalExtrema
from monitor.v20.gpu_scene import prepare_incremental_trace


class IncrementalGpuTests(unittest.TestCase):
    def test_peaks_and_zoom_use_original_samples(self):
        n=200000;x=np.arange(n,dtype=float)*.5;y=np.zeros(n)
        y[8321]=5;y[109999]=-7
        cache=IncrementalExtrema(64,4000)
        for i in range(0,n,1234):cache.append(i,y[i:i+1234])
        for low,high in ((0,x[-1]),(1000,70000)):
            result=prepare_incremental_trace(cache,0,x,y,low,high,200,True,True,.5,False)
            self.assertIsNotNone(result)
            xp,yp=result
            self.assertIn(5,yp);self.assertIn(-7,yp)
            np.testing.assert_array_equal(yp,y[(xp/.5).astype(int)])

    def test_invalid_and_discontinuous_clock_fall_back(self):
        n=100000;x=np.arange(n,dtype=float);y=np.ones(n)
        cache=IncrementalExtrema(64,2000);cache.append(0,y)
        x[50000:]+=.1
        self.assertIsNone(prepare_incremental_trace(cache,0,x,y,0,x[-1],100,True,True,1,False))
        x=np.arange(n,dtype=float);y[50000]=np.nan
        cache.clear();cache.append(0,y)
        self.assertIsNone(prepare_incremental_trace(cache,0,x,y,0,x[-1],100,True,True,1,False))


if __name__=='__main__':unittest.main()

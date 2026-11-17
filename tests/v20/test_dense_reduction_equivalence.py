import unittest
import numpy as np
from monitor.v20.temporal_raster import reduce_dense_trace


class DenseReductionEquivalence(unittest.TestCase):
    def test_matches_first_last_min_max_reference(self):
        rng=np.random.default_rng(314)
        for n in (10001,65539,131077):
            x=np.arange(n,dtype=float)
            for y in (rng.normal(size=n),np.ones(n)):
                for pixels in (128,511):
                    for left,right in ((0.,x[-1]),(x[n//3],x[n//3]+3000.),(-1000.,x[-1]+1000.)):
                        start=max(0,np.searchsorted(x,left,'left')-1)
                        end=min(n,np.searchsorted(x,right,'right')+1)
                        stride=max(1,int(np.ceil((right-left)/pixels)))
                        expected=set()
                        for a in range(start,end,stride):
                            b=min(a+stride,end);part=y[a:b]
                            expected.update((a,b-1,a+int(part.argmin()),a+int(part.argmax())))
                        actual=reduce_dense_trace(x,y,left,right,pixels,True,False,1.)
                        indices=np.array(sorted(expected))
                        np.testing.assert_array_equal(actual[0],x[indices])
                        np.testing.assert_array_equal(actual[1],y[indices])

    def test_gap_at_chunk_boundary_is_not_skipped(self):
        for at in (65536,65537,131072):
            x=np.arange(150000,dtype=float);x[at:]+=.001
            self.assertIsNone(reduce_dense_trace(x,np.ones(len(x)),0,x[-1],1000,True,True,1.))


if __name__=='__main__':unittest.main()

import unittest
import numpy as np
from monitor.v20.incremental_extrema import IncrementalExtrema,worth_caching,windows_overlap


class IncrementalExtremaTests(unittest.TestCase):
    def test_cache_restricted_to_long_single_channel_gpu_roll(self):
        options=dict(running=True,temporal=True,channels=('CH1',),detail=100,
                     style='Rápido',gpu=True,trigger=False)
        self.assertTrue(worth_caching(4000000,2000000,**options))
        self.assertFalse(worth_caching(1000000,2000000,**options))
        for key,value in (('running',False),('temporal',False),('channels',('CH1','CH2')),
                          ('detail',50),('style','Suave'),('gpu',False),('trigger',True),('audio',True)):
            changed=dict(options);changed[key]=value
            self.assertFalse(worth_caching(4000000,2000000,**changed))

    def test_window_overlap_requires_reuse_of_most_samples(self):
        self.assertFalse(windows_overlap(None,(0,1000)))
        self.assertTrue(windows_overlap((0,1000),(200,1200)))
        self.assertFalse(windows_overlap((0,1000),(300,1300)))
        self.assertFalse(windows_overlap((0,1000),(2000,3000)))

    def test_split_batches_preserve_values_and_absolute_positions(self):
        rng=np.random.default_rng(17); values=rng.normal(size=10003)
        cache=IncrementalExtrema(64,1000)
        for start in range(0,len(values),137):cache.append(500+start,values[start:start+137])
        for start,end,valid,first,low,high,last in cache.completed(500,500+len(values)):
            row=values[start-500:end-500]
            self.assertTrue(valid)
            self.assertEqual(first,(start,float(row[0])))
            self.assertEqual(last,(end-1,float(row[-1])))
            self.assertEqual(low,(start+int(row.argmin()),float(row.min())))
            self.assertEqual(high,(start+int(row.argmax()),float(row.max())))

    def test_gaps_in_indices_reset_and_nonfinite_requires_fallback(self):
        cache=IncrementalExtrema(4,2)
        cache.append(0,[1,2,3]);cache.append(30,[2,np.nan,1,0,4,3,2,1,9,8,7,6])
        blocks=cache.completed(0,100)
        self.assertEqual(len(blocks),2)
        self.assertEqual(blocks[0][0],34)
        cache.clear();cache.append(30,[2,np.nan,1,0])
        self.assertFalse(cache.completed(30,34)[0][2])

    def test_partial_blocks_are_not_presented_as_complete(self):
        cache=IncrementalExtrema(4,5)
        cache.append(0,list(range(10)))
        self.assertEqual([b[0] for b in cache.completed(1,8)],[4])
        cache.append(10,[10,11])
        self.assertEqual([b[0] for b in cache.completed(0,12)],[0,4,8])

    def test_display_indices_keep_edges_and_extremes_across_zoom_and_roll(self):
        rng=np.random.default_rng(54);values=rng.normal(size=20007)
        values[107]=-1000;values[15001]=1000
        cache=IncrementalExtrema(64,1000)
        for pos in range(0,len(values),177):cache.append(pos,values[pos:pos+177])
        for start,end,pixels in ((0,20007,100),(23,19341,70),(101,6000,80)):
            window=values[start:end]
            indices=cache.display_indices(start,window,pixels)
            self.assertIsNotNone(indices)
            self.assertEqual(indices[0],0);self.assertEqual(indices[-1],len(window)-1)
            self.assertIn(int(window.argmin()),indices)
            self.assertIn(int(window.argmax()),indices)
            self.assertTrue(np.all(np.diff(indices)>0))
            self.assertLessEqual(len(indices),len(window))

    def test_display_rejects_invalid_or_evicted_blocks(self):
        cache=IncrementalExtrema(4,2)
        values=np.array([1.,2.,3.,4.,5.,np.nan,7.,8.])
        cache.append(0,values)
        self.assertIsNone(cache.display_indices(0,values,2))
        cache.append(8,np.arange(8,dtype=float))
        self.assertIsNone(cache.display_indices(0,np.arange(16,dtype=float),2))

    def test_zoom_with_subpixel_blocks_uses_full_resolution_fallback(self):
        cache=IncrementalExtrema(64,100)
        values=np.arange(1024,dtype=float);cache.append(0,values)
        self.assertIsNone(cache.display_indices(0,values,100))

    def test_multilevel_grouping_keeps_extremes_and_invalid_blocks(self):
        n=200000;values=np.zeros(n);values[8301]=-17;values[170002]=23
        cache=IncrementalExtrema(16,20000)
        for pos in range(0,n,1137):cache.append(pos,values[pos:pos+1137])
        selected=cache.display_indices(3,values[3:-7],40)
        self.assertIn(8301-3,selected);self.assertIn(170002-3,selected)
        self.assertLess(len(selected),1000)
        values[90000]=np.nan;cache.clear();cache.append(0,values)
        self.assertIsNone(cache.display_indices(3,values[3:-7],40))

    def test_clear_discards_every_level_before_refilling(self):
        cache=IncrementalExtrema(4,2000)
        old=np.full(4096,91.);cache.append(0,old)
        self.assertTrue(any(cache._levels[1]))
        cache.clear()
        self.assertIsNone(cache.next_index)
        self.assertTrue(all(not level for level in cache._levels))
        fresh=np.arange(4096,dtype=float);cache.append(20000,fresh)
        selected=cache.display_indices(20000,fresh,20)
        self.assertIsNotNone(selected)
        self.assertEqual(fresh[selected].max(),fresh.max())
        self.assertTrue(all(block[0]>=20000 for level in cache._levels for block in level))


if __name__=='__main__':unittest.main()

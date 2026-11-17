import unittest
import numpy as np

from monitor.v20.io.rf_batch import CompactAdc8RfBatch, RawRfBatch
from monitor.v20.numeric_batch import SampleClock
from monitor.v20.receiver.unoq_acquisition import Configuration


class CompactColumnsTest(unittest.TestCase):
    def test_equivalence_across_counter_wrap_and_batches(self):
        config=Configuration(8,2000000)
        raw_clock=SampleClock(config.timestamp_hz)
        compact_clock=SampleClock(config.timestamp_hz)
        for first,count in ((0xfffffff0,5),(0x180,7)):
            offsets=np.arange(count,dtype=np.uint32)
            rows=np.zeros((count,4),dtype=np.uint32)
            rows[:,0]=first+offsets*config.period
            rows[:,1]=(offsets*37)%256
            rows[:,3]=np.uint32(0xfffffffd)+offsets
            raw=RawRfBatch(rows,config,3,4,12.5)
            compact=CompactAdc8RfBatch.from_records(rows,config,3,4,12.5)
            expected=raw.materialize(raw_clock)
            actual=compact.materialize(compact_clock)
            for key in expected.columns:
                np.testing.assert_array_equal(actual.columns[key],expected.columns[key])
                self.assertEqual(actual.columns[key].dtype,expected.columns[key].dtype)
            self.assertEqual((actual.receiver_generation,actual.receiver_batch_id,actual.published_at),
                             (3,4,12.5))
            self.assertIs(actual.acquisition,config)


if __name__=='__main__':unittest.main()

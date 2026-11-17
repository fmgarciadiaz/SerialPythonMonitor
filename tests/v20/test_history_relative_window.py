import unittest
import numpy as np
from monitor.v20.history import SampleHistory


class RelativeWindowTests(unittest.TestCase):
    def test_contiguous_and_wrapped_match_original_calculation(self):
        for count in (7,17):
            h=SampleHistory(10)
            h.extend(np.arange(count,dtype=float)*.45+1000)
            before=h.data.copy()
            for start,end in ((0,len(h)),(1,len(h)-1)):
                expected=h.window(start,end)-1001.25
                expected-=.125
                actual=h.relative_window(start,end,1001.25,.125)
                np.testing.assert_array_equal(actual,expected)
                self.assertTrue(actual.flags.owndata)
            np.testing.assert_array_equal(h.data,before)


if __name__=='__main__':unittest.main()

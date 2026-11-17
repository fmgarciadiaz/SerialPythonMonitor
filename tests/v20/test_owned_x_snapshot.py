import unittest
import numpy as np
from monitor.v20.display_snapshot import freeze_owned_x_frame


class OwnedXSnapshotTest(unittest.TestCase):
    def test_transfer_x_and_copy_ring_values(self):
        x=np.arange(100,dtype=float)
        ring=np.arange(120,dtype=float)
        frame=freeze_owned_x_frame(x,{'CH1':ring[10:110]},('CH1',))
        self.assertIs(frame[0],x)
        self.assertFalse(x.flags.writeable)
        ring[:]=999
        np.testing.assert_array_equal(frame[1]['CH1'],np.arange(10,110))

    def test_reject_borrowed_axis_and_mismatched_channels(self):
        x=np.arange(101,dtype=float)
        self.assertIsNone(freeze_owned_x_frame(x[1:],{'CH1':x[1:]},('CH1',)))
        self.assertIsNone(freeze_owned_x_frame(x,{'CH1':x},('CH2',)))
        self.assertTrue(x.flags.writeable)

    def test_owned_y_is_transferred_and_borrowed_y_remains_independent(self):
        x=np.arange(100,dtype=float)
        owned=np.arange(100,dtype=float)
        ring=np.arange(120,dtype=float)
        frame=freeze_owned_x_frame(x,{'CH1':owned,'CH2':ring[10:110]},
                                   ('CH1','CH2'),{'CH1'})
        self.assertIs(frame[1]['CH1'],owned)
        self.assertFalse(owned.flags.writeable)
        ring[:]=999
        np.testing.assert_array_equal(frame[1]['CH2'],np.arange(10,110))

    def test_refuses_to_transfer_a_view(self):
        x=np.arange(100,dtype=float); ring=np.arange(110,dtype=float)
        self.assertIsNone(freeze_owned_x_frame(x,{'CH1':ring[10:]},('CH1',),{'CH1'}))
        self.assertTrue(x.flags.writeable)


if __name__=='__main__':unittest.main()

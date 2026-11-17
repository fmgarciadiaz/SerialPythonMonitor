import unittest
from monitor.v20.gpu_scene import frame_budget_interval


class GpuFrameBudgetTests(unittest.TestCase):
    def test_reserves_half_of_gui_and_bounds_timer(self):
        self.assertEqual(frame_budget_interval(9,36),90)
        self.assertEqual(frame_budget_interval(.5,1),16)
        self.assertEqual(frame_budget_interval(100,1000),500)

    def test_invalid_and_unmeasured_costs_keep_existing_policy(self):
        for paint,prepare in ((0,0),(-1,5),(1,-1),(float('nan'),5),(1,float('inf'))):
            self.assertIsNone(frame_budget_interval(paint,prepare))


if __name__=='__main__':unittest.main()

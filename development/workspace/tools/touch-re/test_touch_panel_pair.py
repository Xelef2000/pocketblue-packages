from dataclasses import replace
import unittest
from touch_panel_pair import PanelFrame, paired_cycle, stitch_panels


class PanelPairTests(unittest.TestCase):
    def test_readiness_and_storage_bounds(self):
        panel = PanelFrame(1, 1, 0, bytes(24), (0,)*16, 2, 1, (1, 2), 1)
        self.assertEqual(paired_cycle((panel, panel)), 0)
        self.assertIsNone(paired_cycle((panel, replace(panel, cycle=1))))
        self.assertIsNone(paired_cycle((panel, replace(panel, heat_available=0))))
        other = replace(panel, heat=bytes([7])*24, noise=(9,)*16, status=(4, 8))
        selected, result = stitch_panels((panel, other), left_or_top=0, dimension=2, row_count=2, vertical=True, stride=4)
        self.assertEqual(selected, 0)
        self.assertEqual(result.heat, bytes(8)+bytes([7, 7, 0, 0])*2+bytes(8))
        self.assertEqual(result.noise, (9, 9)+(0,)*14)
        self.assertEqual(result.status, (5, 10))
        self.assertEqual(panel.heat, bytes(24))
        with self.assertRaises(ValueError):
            stitch_panels((panel, other), left_or_top=0, dimension=2, row_count=4, vertical=True, stride=4)
        with self.assertRaises(ValueError):
            stitch_panels((panel, other), left_or_top=0, dimension=3, row_count=2, vertical=False, stride=4)

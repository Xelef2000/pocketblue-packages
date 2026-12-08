import unittest
from touch_segmentation import SegmentationProfile,segment_heat


class SegmentationTests(unittest.TestCase):
    def test_pixel_limit_preserves_segmentation_and_reports_error(self):
        profile=SegmentationProfile(((0.,10),),0.,1.,(1.,)*256,.5,.5,3,
            0.,1.,0.,0.,((-1,-1,0,1),(0,-1,-1,-1),(1,1,0,-1),(0,1,1,1)),4,8)
        result=segment_heat(bytes(288*3),width=2,height=2,noise=0,profile=profile)
        self.assertEqual((result.status,result.boundary_error,result.irregular),(0xffffffff,-2001,True))
        self.assertEqual((result.scan.active_count,result.scan.components[0].count),(1,4))
        with self.assertRaises(ValueError):segment_heat(bytes(288*2),width=2,height=2,noise=0,profile=profile)

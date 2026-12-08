import unittest
from touch_auxiliary import AuxiliaryUpdate
from touch_packet import TouchPacket
from touch_segmentation import SegmentationProfile
from touch_frontend import PairedSegmenter


class FrontendTests(unittest.TestCase):
    def test_packets_to_components_without_native_state(self):
        profile=SegmentationProfile(((0.,10),),0.,1.,(1.,)*256,.5,.5,100,
            0.,1.,0.,0.,((-1,-1,0,1),(0,-1,-1,-1),(1,1,0,-1),(0,1,1,1)),4,8)
        pipeline=PairedSegmenter(profile=profile,width=2,height=2,
            panel_geometry=dict(dimension=2,row_count=1,left_or_top=1))
        updates=(AuxiliaryUpdate('header',(0,7,123)),AuxiliaryUpdate('frequency_noise',(0,(2,4))))
        self.assertIsNone(pipeline.push(TouchPacket(0,0,bytes(2),updates,())))
        result=pipeline.push(TouchPacket(1,0,bytes(2),updates,()))
        self.assertEqual((result.cycle,result.noise,result.region,result.packet_index),(7,4,1,2))
        self.assertEqual((result.result.status,result.result.scan.active_count),(0,1))
        self.assertEqual(result.result.scan.components[0].count,4)
        with self.assertRaises(ValueError):PairedSegmenter(profile=profile,width=3,height=2,
            panel_geometry=dict(dimension=2,row_count=1))

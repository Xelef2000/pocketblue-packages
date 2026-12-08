import unittest
from touch_owned_features import FeatureProfile,extract_features
from touch_segmentation import SegmentationProfile,segment_heat


class OwnedFeatureTests(unittest.TestCase):
    def test_single_peak_features_and_pen_rejection_keep_input_unchanged(self):
        vectors=((-1,-1,0,1),(0,-1,-1,-1),(1,1,0,-1),(0,1,1,1))
        signals=(1.,)+(0.,)*255
        tuning=SegmentationProfile(((0.,10),),0.,1.,signals,.5,.5,100,
            0.,1.,0.,0.,vectors,4,8)
        heat=bytearray([255])*(288*6);heat[2*288+2]=0
        scan=segment_heat(bytes(heat),width=5,height=5,noise=0,profile=tuning).scan
        profile=FeatureProfile(100,100,100,0.,0,0,0,(1.,1.),1.,.01,(1.,1.,1.),3,1.,
            1.,0.,(.1,.2,.3),.5,(.1,.1),1,0,((0,0),)*3,(0.,0.),10,16,240,.5)
        result=extract_features(scan,width=5,height=5,profile=profile)
        feature=result.blobs[0]
        self.assertEqual((result.status,result.active_count),(0,1))
        self.assertEqual(feature.position,(2.,2.))
        self.assertEqual((feature.radius,feature.angle,feature.shape),(.5,0,(1.,1.)))
        self.assertEqual(feature.peaks,[(2,2,1)])
        self.assertEqual(feature.topography,((1,1),)*3)
        rejected=extract_features(scan,width=5,height=5,profile=profile,pen_position=(2.,2.))
        self.assertEqual((rejected.active_count,rejected.blobs[0].pen_rejected),(0,1))
        self.assertEqual((scan.active_count,scan.components[0].state,scan.components[0].label),(1,1,1))

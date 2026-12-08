import unittest
from touch_auxiliary import AuxiliaryUpdate
from touch_packet import TouchPacket
from touch_frontend import PairedSegmenter
from touch_segmentation import SegmentationProfile
from touch_owned_features import FeatureProfile
from touch_owned_classifier import ClassifierProfile,QuadraticModel,ThumbModel
from touch_feature_frontend import PairedFeatureClassifier


class FeatureFrontendTests(unittest.TestCase):
    def test_paired_packets_to_features_scores_and_explicit_pen_context(self):
        vectors=((-1,-1,0,1),(0,-1,-1,-1),(1,1,0,-1),(0,1,1,1))
        profile=SegmentationProfile(((0.,10),),0.,1.,(1.,)+(0.,)*255,.5,.5,100,
            0.,1.,0.,0.,vectors,4,8)
        feature=FeatureProfile(100,100,100,0.,0,0,0,(1.,1.),1.,.01,(1.,1.,1.),3,1.,
            1.,0.,(.1,.2,.3),.5,(.1,.1),1,0,((0,0),)*3,(0.,0.),10,16,240,.5)
        model=QuadraticModel((0.,)*10,tuple((0.,)*(10-i) for i in range(10)),0.,1.,2.,100)
        thumb=ThumbModel(((0,0),(0.,0.),(0.,0.)),10.)
        classifier=ClassifierProfile((0,)*10,(0,)*10,(model,)*4,(0.,0.),(0,0,100.),(0.,)*4,(thumb,)*3,0,(0,)*4)
        pipeline=PairedFeatureClassifier(segmenter=PairedSegmenter(profile=profile,width=5,height=6,
            panel_geometry=dict(dimension=5,row_count=3,left_or_top=1)),feature_profile=feature,
            classifier_profile=classifier,high_noise_threshold=100)
        hot=bytearray([255])*15;hot[12]=0
        for cycle,pen in ((1,None),(2,(2.,2.))):
            updates=(AuxiliaryUpdate('header',(0,cycle,0)),)
            self.assertIsNone(pipeline.push(TouchPacket(0,0,bytes([255])*15,updates,()),palm_active=0,pen_position=pen))
            result=pipeline.push(TouchPacket(1,0,bytes(hot),updates,()),palm_active=0,pen_position=pen)
            self.assertEqual(result.features.blobs[0].position,(2.,2.))
            if pen is None:
                self.assertEqual(result.classification.blobs[0].scores,(1.,)*4)
                self.assertEqual(result.classification.occupied_rows,(4,))
            else:
                self.assertEqual(result.features.active_count,0)
                self.assertEqual(result.classification.blobs,())

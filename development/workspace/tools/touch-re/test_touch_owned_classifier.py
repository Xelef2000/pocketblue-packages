from types import SimpleNamespace
import unittest
from touch_components import Component
from touch_owned_features import BlobFeatures
from touch_owned_classifier import ClassifierProfile,QuadraticModel,ThumbModel,classify_features


class OwnedClassifierTests(unittest.TestCase):
    def test_scores_row_mask_and_inactive_components(self):
        model=QuadraticModel((0.,)*10,tuple((0.,)*(10-i) for i in range(10)),0.,1.,2.,100)
        thumb=ThumbModel(((0,0),(0.,0.),(0.,0.)),10.)
        profile=ClassifierProfile((0,)*10,(0,)*10,(model,)*4,(0.,0.),(0,0,100.),(0.,)*4,(thumb,)*3,0,(0,)*4)
        component=Component((0.,)*8,(1,2,3,4),3,3,0,1,0,1)
        inactive=Component((0.,)*8,(1,0,2,1),2,2,1,0,0,4)
        feature=BlobFeatures(component,shape=(1.,1.),area=3)
        batch=SimpleNamespace(blobs=(feature,BlobFeatures(inactive)))
        result=classify_features(batch,signals=(1.,)*256,profile=profile,height=8,palm_active=1,bias=.5)
        self.assertEqual(result.blobs[0].scores,(2.5,)*4)
        self.assertEqual(result.occupied_rows,(0b11100,))
        self.assertTrue(result.occupied)
        self.assertEqual(len(result.blobs),1)
        self.assertEqual(feature.component.state,1)

import unittest
from touch_components import Component
from touch_owned_features import BlobFeatures
from touch_detection_store import DetectionStore,OtfcContext,encode_detection_blob


class DetectionStoreTests(unittest.TestCase):
    def test_owned_open_update_close_and_reuse(self):
        store=DetectionStore()
        feature=BlobFeatures(Component((1.,)*8,(1,2,3,4),3,3,0,1,0,1),position=(2.,3.),radius=1.)
        def incoming():return encode_detection_blob(feature,(1.,2.,3.,4.))
        slot=store.open(incoming(),strength=1.,threshold=.5,detection_count=1,frame_flags=0)
        self.assertEqual(slot,0)
        self.assertEqual((store.active,store.allocated),(1,1))
        snapshot=store.snapshot(slot)
        self.assertEqual((snapshot.position,snapshot.age,snapshot.kind,snapshot.history_index),((2.,3.),1,4,0))
        feature.position=(3.,4.)
        store.update(slot,incoming(),detection_count=1,weight=.5,frame_flags=1,
            otfc=OtfcContext(False,1.,2,(10,10),100))
        snapshot=store.snapshot(slot)
        self.assertEqual((snapshot.position,snapshot.age,snapshot.history_index),((3.,4.),2,1))
        store.set_kind(slot,1);store.tick_counters(slot,1)
        self.assertEqual(store.snapshot(slot).kind,1)
        store.set_status(slot,0)
        self.assertEqual((store.active,store.allocated),(0,0))
        self.assertEqual(store.open(incoming(),strength=1.,threshold=.5,detection_count=1,frame_flags=0),0)
        self.assertEqual(store.snapshot(0).history_index,0)
        with self.assertRaises(ValueError):store.snapshot(48)

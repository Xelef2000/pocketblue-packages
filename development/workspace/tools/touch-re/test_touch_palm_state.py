import unittest
from touch_palm_state import PalmProfile,PalmState


class PalmStateTests(unittest.TestCase):
    def test_write_decay_wrap_and_lifetime(self):
        state=PalmState(PalmProfile(True,100,21,15,1,(30,42),2,25,0))
        state.map_previous=65530
        written=state.write((0,0,3,3),label_at=lambda x,y:1 if x==y else 0,parent_of=lambda x:x,wanted=1,flag=3)
        self.assertEqual(written,4);self.assertEqual(state.lookup((0,0)),(10,1))
        self.assertEqual(state.decay(5),'decay');self.assertEqual(state.lookup((0,0)),(9,1))
        self.assertEqual(state.advance(65530,pen=0,source=0),0)
        state.observe_palm()
        self.assertEqual(state.advance(5,pen=0,source=0),1)
        self.assertEqual(state.remaining,15)
        self.assertEqual(state.advance(30,pen=0,source=0),0)
        self.assertEqual(state.decay(110),'clear');self.assertEqual(state.lookup((0,0)),(0,0))
        self.assertEqual(state.advance(31,pen=1,source=0),1)

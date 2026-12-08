import unittest
from compare_touch_states import android_states, replay_states, compare_states


class CompleteTouchStatesTests(unittest.TestCase):
    def metadata(self):
        return dict(kind='metadata', mono_ns=1, abs={'47': [0]},
                    slots={'57': [-1, -1], '55': [0, 0], '53': [0, 0], '54': [0, 0]})

    def event(self, code, value, typ=3):
        return dict(kind='event', type=typ, code=code, value=value, kernel_mono_ns=2)

    def test_unchanged_slot_is_retained(self):
        r = [self.metadata(), self.event(57, 1), self.event(53, 10), self.event(54, 20),
             self.event(47, 1), self.event(57, 2), self.event(53, 30), self.event(54, 40),
             self.event(0, 0, 0), self.event(53, 31), self.event(0, 0, 0)]
        self.assertEqual([s for t, s in android_states(r, ('x', 'y'))],
                         [(), ((10, 20), (30, 40)), ((10, 20), (31, 40))])

    def test_replay_release_and_order(self):
        c = dict(id=3, state=7, x=10, y=20, size_x=30, size_y=40, angle_degrees=90)
        d = dict(c, id=4, x=30)
        data = dict(frames=[dict(timestamp_ns=2, batches=[[d, c], [dict(c, state=2)],
                                                        [dict(d, state=0)]])])
        self.assertEqual([s for t, s in replay_states(data, ('x', 'y'))],
                         [(), ((10, 20), (30, 20)), ((30, 20),), ()])

    def test_loss_and_unknown_geometry_rejected(self):
        with self.assertRaises(ValueError):
            list(android_states([self.metadata(), self.event(3, 0, 0)], ('x', 'y')))
        with self.assertRaises(ValueError):
            list(android_states([self.metadata(), self.event(57, 1), self.event(0, 0, 0)],
                                ('major',)))

    def test_unequal_tail_not_equal(self):
        r = [self.metadata(), self.event(57, 1), self.event(0, 0, 0)]
        result = compare_states(dict(frames=[]), r, ('x', 'y'))
        self.assertFalse(result['equal'])
        self.assertIsNone(result['first_mismatch_index'])

import unittest
from compare_touch_replay import android_samples, replay_samples, compare, single_contact_comparison


class TouchComparisonTests(unittest.TestCase):
    def metadata(self):
        return dict(kind='metadata', slots={'57': [-1], '55': [0], '53': [0], '54': [0]},
                    abs={'47': [0]})

    def event(self, code, value, typ=3):
        return dict(kind='event', type=typ, code=code, value=value, kernel_mono_ns=123)

    def test_finger_pen_and_release(self):
        rows = [self.metadata(), self.event(57, 5), self.event(53, 10), self.event(54, 20),
                self.event(0, 0, 0), self.event(55, 1), self.event(53, 30), self.event(0, 0, 0),
                self.event(57, -1), self.event(0, 0, 0)]
        samples = list(android_samples(rows))
        self.assertEqual(len(samples), 1)
        self.assertEqual((samples[0]['x'], samples[0]['y']), (10, 20))
        with self.assertRaises(ValueError):
            list(android_samples([self.metadata(), self.event(3, 0, 0)]))

    def test_service_projection(self):
        contact = dict(id=1, state=7, x=10, y=20, size_x=30, size_y=40, angle_degrees=100)
        replay = dict(frames=[dict(timestamp_ns=123, batches=[[contact, dict(contact, id=254),
                                                           dict(contact, state=2)]])])
        self.assertEqual(list(replay_samples(replay)),
                         [dict(time=123, x=10, y=20, major=40, minor=30, angle=-80)])

    def test_fixed_projection_no_matching_fit(self):
        a = dict(time=123, x=10, y=20)
        b = dict(time=124, x=11, y=20)
        self.assertTrue(compare([a, a, b], [a, b], ('x', 'y'))['same_count'])
        result = compare([a, b], [b, a], ('x', 'y'))
        self.assertFalse(result['shared_prefix_exact'])
        self.assertEqual(result['first_mismatch_index'], 0)

    def test_span_windows_do_not_reuse_neighbour_samples(self):
        spans = [dict(start_ns=100, end_ns=200, inherited=False, max_contacts=1, complete=True),
                 dict(start_ns=210, end_ns=300, inherited=False, max_contacts=1, complete=True)]
        samples = [dict(time=t, x=t, y=0) for t in (100, 204, 205, 210, 300)]
        result = single_contact_comparison(samples, samples, dict(contact_spans=spans), 0, 20)
        self.assertEqual(result['spans'][0]['window_end_ns'], 205)
        self.assertEqual(result['spans'][1]['window_start_ns'], 205)
        self.assertEqual(sum(s['replay_changes'] for s in result['spans']), len(samples))
        spans[0]['inherited'] = True
        self.assertEqual(len(single_contact_comparison(samples, samples, dict(contact_spans=spans), 0)['spans']), 1)

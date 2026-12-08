import unittest
from verify_touch_replay import verify


class ReplayVerificationTests(unittest.TestCase):
    def data(self):
        return dict(library_sha256='a', capture_sha256='b', descriptor_sha256='c',
                    frames=[dict(timestamp_ns=1, batches=[[dict(id=2, state=7, x=10)]])])

    def test_exact_and_state_difference(self):
        a, b = self.data(), self.data()
        self.assertTrue(verify(a, b)['equal'])
        b['frames'][0]['batches'][0][0]['id'] = 3
        self.assertFalse(verify(a, b)['equal'])

    def test_extra_tail_and_provenance(self):
        a, b = self.data(), self.data()
        b['frames'].append(dict(timestamp_ns=2, batches=[]))
        self.assertFalse(verify(a, b)['equal'])
        b['capture_sha256'] = 'd'
        with self.assertRaises(ValueError):
            verify(a, b)

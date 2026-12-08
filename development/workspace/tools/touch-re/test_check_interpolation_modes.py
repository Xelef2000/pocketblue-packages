import unittest
from check_interpolation_modes import audit


class ModeAuditTests(unittest.TestCase):
    def entry(self, **changes):
        return dict(dict(stage='interpolation_mode', object=1, counter=3,
                         timestamp_ns=3_000_000_001, mode=1, previous_mode=0,
                         stamp=1_000_000_000, valid=0, pair_bits=0xffffffff,
                         category=1, report_state=7, prior_category=1,
                         noisy_mode=0, report_mode=0, hold=0), **changes)

    def offset(self, **changes):
        return dict(dict(stage='interpolation_offset', object=1, counter=3,
                         timestamp_ns=3_000_000_100, previous_mode=1, mode=2), **changes)

    def test_timeout_and_mismatch(self):
        result = audit([self.entry(), self.offset()])
        self.assertEqual(result['counts']['modes_exact'], 1)
        result = audit([self.entry(), self.offset(mode=1)])
        self.assertEqual(len(result['differences']), 1)

    def test_buffered_counter_and_object_do_not_match(self):
        result = audit([self.entry(), self.offset(counter=2), self.offset(object=2)])
        self.assertNotIn('matched', result['counts'])
        self.assertEqual(result['counts']['pending_at_end'], 1)

    def test_supersession_and_time_bound(self):
        result = audit([self.entry(), self.entry(), self.offset(timestamp_ns=4_000_000_000)])
        self.assertEqual(result['counts']['superseded'], 1)
        self.assertEqual(result['counts']['outside_time_bound'], 1)
        self.assertNotIn('matched', result['counts'])

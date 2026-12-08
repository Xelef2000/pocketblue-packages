"""Synthetic comparison checks; no captured or proprietary data required."""
import importlib.util
from pathlib import Path
import struct
import unittest

spec = importlib.util.spec_from_file_location('compare_pen', Path(__file__).with_name('compare-pen-replay.py'))
compare = importlib.util.module_from_spec(spec)
spec.loader.exec_module(compare)


def event(typ, code, value=0):
    return dict(kind='event', type=typ, code=code, value=value, kernel_mono_ns=100)


class ComparisonTests(unittest.TestCase):
    def metadata(self):
        return dict(kind='metadata', slots={'57': [12], '55': [1], '53': [10],
                                          '54': [20], '58': [30]}, abs={'47': [0]})

    def test_initial_tool_and_coordinates_survive_partial_update(self):
        samples = list(compare.android_samples([self.metadata(), event(3, 58, 40), event(0, 0)]))
        self.assertEqual(samples, [dict(time=100, x=10, y=20, pressure=40, tool=1)])

    def test_lift_and_unchanged_sync_do_not_emit(self):
        self.assertEqual(list(compare.android_samples([
            self.metadata(), event(0, 0), event(3, 57, -1), event(0, 0)])), [])

    def test_dropped_events_and_invalid_slot_rejected(self):
        for bad in (event(0, 3), event(3, 47, 1)):
            with self.assertRaises(ValueError):
                list(compare.android_samples([self.metadata(), bad]))

    def test_pressure_anchor_requires_mutual_uniqueness(self):
        point = dict(time=100, pressure=12, tool=1)
        self.assertEqual(list(compare.unique_anchors([point], [point], 10)), [(0, 0)])
        self.assertEqual(list(compare.unique_anchors([point, point], [point], 10)), [])
        self.assertEqual(list(compare.unique_anchors([point], [point, point], 10)), [])
        self.assertEqual(list(compare.unique_anchors([point], [dict(point, tool=15)], 10)), [])
        self.assertEqual(list(compare.unique_anchors([dict(point, pressure=0)], [point], 10)), [])

    def test_projected_sequence_only_removes_consecutive_equal_tuples(self):
        a = dict(time=1, x=10, y=20, pressure=0, tool=15)
        b = dict(a, time=2, pressure=123)
        c = dict(a, time=3)
        summary = compare.projected_sequence_comparison([a, a, b, b, c], [a, b, c])
        self.assertEqual(summary['replay_projected_changes'], 3)
        self.assertEqual(summary['exact_tuples'], 3)
        # Never search for a best matching subsequence when lengths disagree.
        summary = compare.projected_sequence_comparison([a, b, c], [a, c])
        self.assertFalse(summary['same_count'])
        self.assertNotIn('exact_tuples', summary)
        summary = compare.projected_sequence_comparison([a, b], [b, a])
        self.assertEqual(summary['exact_tuples'], 0)

    def test_hover_pressure_and_absence(self):
        raw = bytearray(32)
        raw[1] = 9  # Present eraser, not in contact.
        struct.pack_into('<iiH', raw, 4, 10, 20, 100)
        missing = bytearray(raw)
        missing[1] = 0
        result = {'frames': [{'timestamp_ns': 100, 'windows': [
            {'intermediate_reports_hex': [raw.hex(), missing.hex()]}]}]}
        self.assertEqual(list(compare.replay_samples(result)),
                         [dict(time=100, x=10, y=20, pressure=0, tool=15)])

    def test_symmetric_projection_reports_tail_without_search(self):
        a = dict(time=1, x=10, y=20, pressure=0, tool=1)
        b = dict(a, time=2, pressure=123)
        c = dict(a, time=3, pressure=124)
        result = compare.symmetric_projection_comparison([a, b, b, c], [a, a, b])
        self.assertTrue(result['shared_prefix_exact'])
        self.assertEqual(result['compared_prefix_length'], 2)
        self.assertEqual(result['replay_tail_timestamps'], [3])
        result = compare.symmetric_projection_comparison([a, c, b], [a, b])
        self.assertFalse(result['shared_prefix_exact'])
        self.assertEqual(result['first_mismatch_index'], 1)

    def test_button_transitions_ignore_repeated_records(self):
        records = []
        for flags in (1, 5, 5, 1):
            raw = bytearray(32)
            raw[1] = flags
            records.append(raw.hex())
        replay = {'frames': [{'timestamp_ns': 100, 'windows': [
            {'intermediate_reports_hex': records}]}]}
        self.assertEqual(list(compare.replay_button_edges(replay)), [(100, 1), (100, 0)])
        result = compare.button_comparison(replay, [event(1, 331, 1), event(1, 331, 0)])
        self.assertTrue(result['ordered_values_match'])
        self.assertEqual(result['dt_ms']['max'], 0)
        self.assertFalse(compare.button_comparison(replay, [])['ordered_values_match'])
        self.assertFalse(compare.button_comparison(replay, [event(1, 331, 1)])['ordered_values_match'])
        with self.assertRaises(ValueError):
            compare.button_comparison(replay, [event(0, 3)])

    def test_eraser_contact_uses_bit_four_not_tip_contact_bit(self):
        samples = []
        for flags in (1, 3, 9, 25):
            raw = bytearray(32)
            raw[1] = flags
            struct.pack_into('<iiH', raw, 4, 10, 20, 123)
            replay = {'frames': [{'timestamp_ns': 100, 'windows': [
                {'intermediate_reports_hex': [raw.hex()]}]}]}
            samples.append(next(compare.replay_samples(replay)))
        self.assertEqual([(s['tool'], s['pressure']) for s in samples],
                         [(1, 0), (1, 123), (15, 0), (15, 123)])


if __name__ == '__main__':
    unittest.main()

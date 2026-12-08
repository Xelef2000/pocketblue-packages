import unittest
from compare_position_inputs import compare_position


class PositionInputComparisonTests(unittest.TestCase):
    def test_geometry_uses_counter_order_not_coordinates(self):
        live = [dict(stage='position_geometry', object=1, counter=8,
                     timestamp_ns=100, previous_x_bits=123)]
        events = [dict(timestamp_ns=100, stage_inputs=[],
                       tip_geometry=[dict(counter=8, previous_x_bits=456)])]
        result = compare_position(live, events)
        self.assertEqual(result['counts']['position_geometry:matched'], 1)
        self.assertEqual(len(result['differences']), 1)
        self.assertEqual(compare_position(live*2, events)['counts']
                         ['position_geometry:unresolved'], 1)

    def test_ordered_and_mismatched_counts(self):
        live = [dict(stage='position_offset', object=1, counter=8, tilt=v,
                     timestamp_ns=100+i) for i, v in enumerate((2, 3))]
        events = [dict(timestamp_ns=100+i, stage_inputs=[
            dict(stage='tip_offset', counter=8, tilt=v)]) for i, v in enumerate((2, 4))]
        result = compare_position(live, events)
        self.assertEqual(result['counts']['position_offset:matched'], 2)
        self.assertEqual(result['counts']['position_offset:exact'], 1)
        self.assertEqual(len(result['differences']), 1)
        self.assertEqual(compare_position(live[:1], events)['counts']
                         ['position_offset:unresolved'], 2)

    def test_combination_pair(self):
        live = [dict(stage='position_model', object=1, counter=8, method=3, timestamp_ns=100),
                dict(stage='position_combine', object=1, method=3, row3_x=123, timestamp_ns=101)]
        events = [dict(timestamp_ns=100, stage_inputs=[
            dict(stage='PerformXgBoostPrediction', counter=8, method=3),
            dict(stage='CombineCoarseAndFinePosition', method=3, row3_x=123)])]
        self.assertEqual(compare_position(live, events)['counts']['position_combine:exact'], 1)
        with self.assertRaises(ValueError):
            compare_position(live[1:], events)

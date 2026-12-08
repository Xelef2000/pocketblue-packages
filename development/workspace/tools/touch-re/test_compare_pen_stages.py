import unittest
from compare_pen_stages import compare, parse_trace, parse_position_line, POSITION_FIELDS


class StageComparisonTests(unittest.TestCase):
    def test_position_geometry_schema(self):
        line = (' task-1 [001] .... 12.000001: position_geometry: (0xabc) '
                'object=1 counter=2 previous_x_bits=3 previous_y_bits=4 '
                'current_x_bits=5 current_y_bits=6')
        self.assertEqual(parse_position_line(line)['current_y_bits'], 6)
        self.assertEqual(parse_trace(line), [])
        with self.assertRaises(ValueError):
            parse_position_line(line.rsplit(' ', 1)[0])

    def test_interpolation_scalar_schema(self):
        for stage in ('interpolation_mode', 'interpolation_offset', 'interpolation_triangle'):
            fields = sorted(POSITION_FIELDS[stage])
            line = (f' task-1 [001] .... 12.000001: {stage}: (0xabc) ' +
                    ' '.join(f'{field}={2**64-1 if field.endswith("_bits") else 1}'
                             for field in fields))
            row = parse_position_line(line)
            self.assertEqual(row['correction_bits'], 2**64-1)
            self.assertEqual(parse_trace(line), [])
            with self.assertRaises(ValueError):
                parse_position_line(line.rsplit(' ', 1)[0])

    def test_feature_union_schema(self):
        for axis in ('x', 'y'):
            line = (f' task-1 [001] .... 12.000001: position_features_{axis}: (0xabc) '
                    'object=1 model=4 method=7 ' +
                    ' '.join(f'f{i}={2**64-1-i}' for i in range(25)))
            self.assertEqual(parse_position_line(line)['f0'], 2**64-1)
            self.assertEqual(parse_trace(line), [])
            with self.assertRaises(ValueError):
                parse_position_line(line.rsplit(' ', 1)[0])

    def test_position_schema(self):
        voltage = (' task-1 [001] .... 12.000001: position_voltage: (0xabc) '
                   'object=1 input=2 counter=3 voltage_bits=1065353216 reference_bits=1061997773')
        self.assertEqual(parse_position_line(voltage)['voltage_bits'], 1065353216)
        self.assertEqual(parse_trace(voltage), [])
        line = (' task-1 [001] .... 12.000001: position_model: (0xabc) '
                'object=1 input=2 counter=3 model=0 method=3 history=1 flags=123')
        self.assertEqual(parse_position_line(line)['flags'], 123)
        self.assertEqual(parse_trace(line), [])
        with self.assertRaises(ValueError):
            parse_position_line(line + ' unexpected=1')

    def test_parse_and_match(self):
        row = parse_trace(' task-1 [001] .... 123.000001: pre_filter: (0x123) '
                          'report=123 x=-1 y=2 counter=3 tick=4 category=5 '
                          'correction_x=6 correction_y=-7 mode=1')[0]
        self.assertEqual(row['timestamp_ns'], 123000001000)
        event = {'stage': 'position_filter', 'timestamp_ns': row['timestamp_ns'],
                 'before': row.copy()}
        self.assertEqual(compare([row], [event])['counts']['position_filter:exact'], 1)
        event['before']['xy'] = [9, 2]
        self.assertEqual(len(compare([row], [event])['differences']), 1)
        self.assertEqual(compare([row, row.copy()], [event])['counts']
                         ['position_filter:ambiguous'], 1)
        event['timestamp_ns'] += 100000000
        self.assertEqual(compare([row], [event])['counts']['position_filter:unmatched'], 1)

    def test_bad_line(self):
        with self.assertRaises(ValueError):
            parse_trace('unexpected event')

    def test_null_list_head_excluded(self):
        row = dict(timestamp_ns=1, stage='smoothing', counter=0, tick=0,
                   category=0, xy=[0, 0], correction_xy=[0, 0], report_mode=0, report=0)
        result = compare([row], [dict(stage='smoothing', timestamp_ns=1, before=row)])
        self.assertEqual(result['null_report_rows'], 1)
        self.assertEqual(result['counts']['smoothing:unmatched'], 1)

    def test_explicit_counter_and_tick_offsets(self):
        row = dict(timestamp_ns=1, stage='jitter', counter=1, tick=100,
                   category=5, xy=[1, 2], correction_xy=[0, 0], report_mode=1)
        before = dict(row, counter=255, tick=89)
        event = dict(stage='jitter', timestamp_ns=1, before=before)
        self.assertEqual(compare([row], [event], counter_offset=2, tick_offset=10,
                                 tick_tolerance=1)['counts']['jitter:exact'], 1)
        self.assertEqual(compare([row], [event], counter_offset=2, tick_offset=10)
                         ['counts']['jitter:unmatched'], 1)

    def test_tick_wrap(self):
        row = dict(timestamp_ns=1, stage='interpolation', counter=1, tick=3,
                   category=1, xy=[1, 2], correction_xy=[0, 0], report_mode=0)
        event = dict(stage='interpolation', timestamp_ns=1,
                     before=dict(row, tick=65530))
        result = compare([row], [event], tick_offset=9, tick_bits=16)
        self.assertEqual(result['counts']['interpolation:exact'], 1)
        self.assertEqual(compare([row], [event], tick_offset=9)['counts']
                         ['interpolation:unmatched'], 1)

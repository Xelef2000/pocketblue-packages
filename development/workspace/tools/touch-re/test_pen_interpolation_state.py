"""Synthetic timeout boundaries and stock differential state transitions."""
import os
import random
import unittest
from pen_interpolation_state import InterpolationState


class StateTests(unittest.TestCase):
    def test_timeout_strictly_greater_than_two_seconds(self):
        args = dict(valid=False, pair=(0, 0), category=0, report_state=0,
                    prior_category=0, noisy_mode=0, report_mode=0, hold=False)
        stage = InterpolationState()
        self.assertTrue(stage.update(**args, clock=lambda: 100))
        stage.update(**args, clock=lambda: 2000000100)
        self.assertEqual(stage.mode, 1)
        stage.update(**args, clock=lambda: 2000000101)
        self.assertEqual(stage.mode, 2)


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private stock library not supplied')
class StockStateTests(unittest.TestCase):
    def test_differential(self):
        from stock_runtime import StockRuntime
        r = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        obj, report = r.alloc(0x180), r.alloc(0xc0)
        rng = random.Random(31016)
        for index in range(12000):
            mode = rng.randrange(3)
            timestamp = 10000000000
            now = timestamp + rng.choice((-1, 0, 1999999999, 2000000000, 2000000001, 3000000000))
            args = dict(valid=bool(rng.randrange(2)), pair=(rng.choice((-1, 0, 1)), rng.choice((-1, 0, 1))),
                        category=rng.choice((*range(8), 0xffffffff)), report_state=rng.randrange(8),
                        prior_category=rng.choice((*range(8), 0xffffffff)), noisy_mode=rng.randrange(4),
                        report_mode=rng.choice((*range(4), 0xffffffff)), hold=bool(rng.randrange(2)))
            calls = []
            def clock(*unused):
                value = now + len(calls)
                calls.append(value)
                return value
            r.callbacks['_ZNSt3__16chrono12steady_clock3nowEv'] = clock
            r.write(obj + 0x100, '<iiq', 99, mode, timestamp)
            r.write(obj + 0xa0, '<I', args['prior_category'])
            r.uc.mem_write(obj + 0xb2, bytes(range(14)))
            r.write(report + 0xb6, '<B', args['valid'])
            r.write(report + 0x84, '<hh', *args['pair'])
            r.write(report + 0x94, '<I', args['report_mode'])
            r.write(report + 0xa0, '<I', args['report_state'])
            r.write(report + 0xa8, '<I', args['category'])
            r.write(report + 0xbc, '<B', args['hold'])
            r.call(0x5eba8c, obj, report, args['noisy_mode'])
            stock_calls = list(calls)
            calls.clear()
            stage = InterpolationState(mode, 99, timestamp)
            clear = stage.update(**args, clock=clock)
            self.assertEqual(r.read(obj + 0x100, '<iiq'),
                             (stage.previous_mode, stage.mode, stage.timestamp_ns), index)
            self.assertEqual(calls, stock_calls, index)
            expected = bytes([255]*6 + [6, 7] + [255]*6) if clear else bytes(range(14))
            self.assertEqual(bytes(r.uc.mem_read(obj + 0xb2, 14)), expected, index)

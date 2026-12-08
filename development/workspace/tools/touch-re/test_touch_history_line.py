import os
import random
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
class HistoryLineOracleTests(unittest.TestCase):
    def test_set_line_whole_object_both_overloads(self):
        from stock_runtime import StockRuntime
        from reference_touch_history_line_hook import set_line
        r = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        obj, thresholds, bounds, first, second = [r.alloc(n) for n in (64, 8, 8, 8, 8)]
        rng = random.Random(2026110816)
        for i in range(8000):
            r.uc.mem_write(obj, rng.randbytes(64))
            r.write(obj, '<2Q', thresholds, bounds)
            r.write(thresholds, '<2f', rng.choice([0., 1., 10.]), rng.choice([0., 1., 10.]))
            for ptr in (first, second):
                r.write(ptr, '<2f', *[rng.choice([0., -0., 1., 10., rng.uniform(-200, 200)]) for _ in range(2)])
            before = bytes(r.uc.mem_read(obj, 64))
            set_line(r, obj, first, second)
            expected = bytes(r.uc.mem_read(obj, 64))
            for address in (0x69d520, 0x69d5b8):
                r.uc.mem_write(obj, before)
                r.call(address, obj, first, second)
                self.assertEqual(bytes(r.uc.mem_read(obj, 64)), expected, (i, address))

    def test_coordinates_and_border_output_guard(self):
        from stock_runtime import StockRuntime
        from reference_touch_history_line_hook import line_state
        from reference_touch_velocity_hook import put_float, get_float
        from touch_history_line import from_x, from_y, on_border
        from unicorn import arm64_const as arm
        r = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        obj, bounds, out = [r.alloc(n) for n in (64, 8, 16)]
        rng = random.Random(2026110817)
        for i in range(10000):
            r.uc.mem_write(obj, rng.randbytes(64))
            r.write(obj+8, '<Q', bounds)
            r.write(bounds, '<2f', 100., 200.)
            slope = rng.choice([0., -0., -10., .1, 1., 10.])
            intercept = rng.uniform(0, 200) if slope == 0. else rng.uniform(-300, 300)
            r.write(obj+0x10, '<2f', slope, intercept)
            r.write(obj+0x18, '<B', rng.choice([0, 0, 0, 1, 2, 255]))
            r.write(obj+0x1c, '<f', rng.uniform(-100, 200))
            border = rng.choice([0, 1, 2, 4, 8, 255])
            put_float(r.uc, arm.UC_ARM64_REG_S0, rng.uniform(-300, 300))
            coordinate = get_float(r.uc, arm.UC_ARM64_REG_S0)
            state = line_state(r, obj)
            before = bytes(r.uc.mem_read(obj, 64))
            for address, expected in ((0x69d62c, on_border(border, *state)),
                                      (0x69d728, from_x(coordinate, *state)),
                                      (0x69d78c, from_y(coordinate, *state))):
                r.write(out, '<4f', *expected, 123., -456.)
                expected_bytes = bytes(r.uc.mem_read(out, 16))
                r.write(out, '<4f', 789., -987., 123., -456.)
                r.uc.reg_write(arm.UC_ARM64_REG_X8, out)
                put_float(r.uc, arm.UC_ARM64_REG_S0, coordinate)
                r.call(address, obj, border)
                self.assertEqual(bytes(r.uc.mem_read(out, 16)), expected_bytes, (i, address))
                self.assertEqual(bytes(r.uc.mem_read(obj, 64)), before, i)

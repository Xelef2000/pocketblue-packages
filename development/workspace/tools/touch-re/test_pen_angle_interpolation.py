import os
import random
import unittest
from pen_angle_interpolation import interpolate_angle, fill_angle_gaps


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
class AngleInterpolationOracleTests(unittest.TestCase):
    def test_modes_missing_values_and_wrap(self):
        from stock_runtime import StockRuntime
        r = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        obj, data = r.alloc(0x180), r.alloc(16)
        rng = random.Random(2026110903)
        for i in range(6000):
            history = tuple(rng.choice((65535, rng.randrange(65536))) for _ in range(4))
            value = rng.choice((0, 1, 20000, 20001, 36000, 65535, rng.randrange(65536)))
            mode = rng.randrange(4)
            for helper in (False, True):
                initial = rng.randbytes(16)
                r.uc.mem_write(data, initial)
                r.write(data, '<4H', *history)
                r.write(obj+0x104, '<I', mode)
                if helper:
                    expected = fill_angle_gaps(history, value)
                    r.call(0x5ecddc, obj, data, value)
                else:
                    output, expected = interpolate_angle(history, value, mode)
                    result = r.call(0x5ec51c, obj, data, value)
                    self.assertEqual(result, output, (i, history, value, mode))
                self.assertEqual(r.read(data, '<4H'), expected, (i, history, value, mode, helper))
                self.assertEqual(bytes(r.uc.mem_read(data+8, 8)), initial[8:])

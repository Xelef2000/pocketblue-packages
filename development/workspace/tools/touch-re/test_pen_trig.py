import math
import os
import random
import struct
import unittest
from pen_trig import bearing, cosine


class TrigTests(unittest.TestCase):
    def test_axes_and_zero(self):
        self.assertEqual(bearing(0, 0), 135)
        self.assertEqual(bearing(1, 0), 360)
        self.assertEqual(bearing(0, 1), 90)
        self.assertEqual(cosine(0), 1)

    def test_nonfinite_rejected(self):
        with self.assertRaises(ValueError):
            cosine(float('inf'))
        with self.assertRaises(ValueError):
            bearing(float('nan'), 0)


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private stock library not supplied')
class StockTrigTests(unittest.TestCase):
    def test_differential(self):
        from stock_runtime import StockRuntime
        from unicorn import arm64_const as arm
        r = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        rng = random.Random(31018)
        bits = lambda v: struct.unpack('<I', struct.pack('<f', v))[0]
        for i in range(12000):
            x, y = [rng.uniform(-10000, 10000) for _ in range(2)]
            if i % 4 == 0:
                x, y = rng.choice((0., -0., 1., -1.)), rng.choice((0., -0., 1., -1.))
            r.uc.reg_write(arm.UC_ARM64_REG_S0, bits(x))
            r.uc.reg_write(arm.UC_ARM64_REG_S1, bits(y))
            r.call(0x2ef0d0)
            self.assertEqual(r.uc.reg_read(arm.UC_ARM64_REG_S0), bits(bearing(x, y)), ('bearing', i, x, y))
            angle = rng.uniform(-100, 100) if i % 4 else rng.choice((0., -0., math.pi, 2*math.pi))
            r.uc.reg_write(arm.UC_ARM64_REG_S0, bits(angle))
            r.call(0x2ef010)
            self.assertEqual(r.uc.reg_read(arm.UC_ARM64_REG_S0), bits(cosine(angle)), ('cosine', i, angle))

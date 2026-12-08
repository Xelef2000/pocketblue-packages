import os
import random
import unittest
from pen_tip_offset import TipOffset


class TipOffsetTests(unittest.TestCase):
    def test_rejection_and_entry_reset(self):
        stage = TipOffset()
        args = dict(previous=(0, 0), current=(1, 0), tilt=100, azimuth=0,
                    counter=1, valid=False, tilt_threshold=200,
                    angle_alpha=.5, tilt_alpha=.5, scale=(1000, 1000))
        self.assertEqual(stage.update(**args, coefficients=(0, 0, 1, 0, 0)), (0, 0, False))
        self.assertEqual(stage.history, [65535.] * 5)
        self.assertEqual(stage.entry_field, 50)
        self.assertEqual(stage.update(**args, coefficients=(0, 0, .25, 0, 0)), (250, 0, True))
        self.assertEqual(stage.entry_field, 0)


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private stock library not supplied')
class StockTipOffsetTests(unittest.TestCase):
    def test_differential_sequences(self):
        from stock_runtime import StockRuntime
        r = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        obj, inp, out, coeff, config, scales = (r.alloc(n) for n in (0xc00, 0x300, 0x100, 0x140, 0x500, 0x100))
        r.write(obj + 0x10, '<Q', coeff)
        r.write(obj + 0x108, '<QQ', scales, config)
        rng = random.Random(31019)
        stage = TipOffset()
        for i in range(6000):
            if i % 100 == 0:
                stage = TipOffset(previous_counter=0xfffffffd)
                r.write(obj + 0xb30, '<5dI', *stage.history, stage.previous_counter)
                r.write(obj + 0x93c, '<B', stage.entry_field)
            coefficients = (rng.uniform(-.03, .03), rng.uniform(-.1, .1),
                            rng.choice((0, .1, .5, 1)), rng.uniform(-1e-6, 1e-6), rng.uniform(-1e-6, 1e-6))
            previous = (rng.uniform(-10, 10), rng.uniform(-10, 10))
            current = tuple(v + rng.uniform(-2, 2) for v in previous)
            if i % 17 == 0:
                current = previous
            tilt = rng.choice((0, 1000, 3000, 9000, 65535))
            azimuth = rng.choice((0, 8999, 9000, 17999, 18000, 27000, 27001, 35999, 36000, 65535))
            counter = (stage.previous_counter + rng.choice((0, 1, 2, 3, 8))) & 0xffffffff
            valid = bool(rng.randrange(2))
            aa, ta = rng.choice((0, .1, .5, 1)), rng.choice((0, .1, .5, 1))
            scale = (1000., 1200.)
            r.write(obj + 0x9e0, '<2d', *previous)
            r.write(obj + 0x9f0, '<2d', *current)
            r.write(coeff + 0x50, '<3f', *coefficients[:3])
            r.write(coeff + 0x60, '<2f', *coefficients[3:])
            r.write(config + 0x4d4, '<3f', 3000., aa, ta)
            r.write(scales + 0x60, '<2f', *scale)
            r.write(inp, '<I', counter)
            r.write(out + 0x60, '<HH', tilt, azimuth)
            r.write(out + 0x81, '<B', valid)
            r.call(0x66b8f0, obj, inp, out)
            expected = stage.update(previous, current, tilt, azimuth, counter, valid,
                                    coefficients, 3000., aa, ta, scale)
            actual = (*r.read(out + 0x64, '<ii'), bool(r.read(out + 0x81, '<B')[0]))
            self.assertEqual(actual, expected, i)
            self.assertEqual(r.read(obj + 0xb30, '<5dI'), (*stage.history, stage.previous_counter), i)
            self.assertEqual(r.read(obj + 0x93c, '<B')[0], stage.entry_field, i)

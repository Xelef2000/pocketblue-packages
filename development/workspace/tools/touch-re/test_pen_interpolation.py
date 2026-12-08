"""Synthetic and private differential checks for counter-based interpolation."""
import os
import random
import unittest
from pen_interpolation import interpolate
from pen_pressure import f32


class InterpolationTests(unittest.TestCase):
    def test_constant_and_counter_wrap(self):
        point = (123, -456, .5)
        self.assertEqual(interpolate(point, point, point, (250, 252, 2, 255)), point)
        args = ((100, 200, .1), (20, 30, .2), (300, 100, .7))
        self.assertEqual(interpolate(*args, (250, 252, 2, 255)),
                         interpolate(*args, (0, 2, 8, 5)))

    def test_invalid_and_degenerate(self):
        point = (1, 2, .5)
        for counters in ((0, 0, 2, 1), (0, 2, 2, 1), (0, 2, 3, 256)):
            with self.assertRaises(ValueError):
                interpolate(point, point, point, counters)
        with self.assertRaises(ValueError):
            interpolate((1, 2, float('nan')), point, point, (0, 1, 2, 1))


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private stock library not supplied')
class StockInterpolationTests(unittest.TestCase):
    def test_differential(self):
        from stock_runtime import StockRuntime
        r = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        state, target, current = (r.alloc(n) for n in (0x80, 0xc0, 0xc0))
        rng = random.Random(31015)
        for index in range(6000):
            base = rng.randrange(256)
            a, b = rng.sample(range(1, 256), 2)
            t = rng.randrange(256)
            counters = (base, (base + a) % 256, (base + b) % 256, (base + t) % 256)
            points = [(rng.randrange(-20000, 20000), rng.randrange(-20000, 20000),
                       f32(rng.random())) for _ in range(3)]
            if index % 5 == 0:
                points[2] = points[0]
            previous, origin, new = points
            r.write(state + 0x20, '<iiB', *previous[:2], counters[1])
            r.write(state + 0x2c, '<f', previous[2])
            r.write(state + 0x34, '<iiB', *origin[:2], counters[0])
            r.write(state + 0x40, '<f', origin[2])
            r.write(current, '<iiB', *new[:2], counters[2])
            r.write(current + 0xc, '<f', new[2])
            r.write(target + 8, '<B', counters[3])
            r.call(0x5ec75c, state, target, current)
            actual = (*r.read(target, '<ii'), r.read(target + 0xc, '<f')[0])
            self.assertEqual(actual, interpolate(*points, counters), index)

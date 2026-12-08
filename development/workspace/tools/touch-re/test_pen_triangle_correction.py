import os
import random
import unittest
from pen_triangle_correction import triangle_correction
from pen_interpolation_correction import signed32


class TriangleTests(unittest.TestCase):
    def test_boundaries(self):
        for distance in (5, 6, 299, 300):
            self.assertEqual(triangle_correction((distance, 0), (0, 0), (0, 0), 1),
                             (0, 0) if 5 < distance < 300 else None)
        self.assertEqual(triangle_correction((10, 0), (0, 0), (1, 0), .5), (1, 0))
        self.assertEqual(triangle_correction((10, 0), (0, 0), (1, 0), .5, True), (10, 0))
        self.assertIsNone(triangle_correction((50000, 0), (0, 0), (0, 0), 1))


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
class OracleTests(unittest.TestCase):
    def test_both_overloads(self):
        from stock_runtime import StockRuntime
        r = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        obj, cfg, output = r.alloc(0x180), r.alloc(0x100), r.alloc(16)
        r.write(obj, '<Q', cfg)
        rng = random.Random(2026110302)
        for i in range(6000):
            first = tuple(rng.randint(-10000, 10000) for _ in range(2))
            delta = (rng.choice((0, 5, 6, 299, 300)), 0) if i % 3 == 0 else tuple(rng.randint(-300, 300) for _ in range(2))
            second = tuple(signed32(a-b) for a, b in zip(first, delta))
            previous = tuple(rng.randint(-100, 100) for _ in range(2))
            xy = tuple(v + rng.randint(-30, 30) for v in previous)
            if i % 17 == 0:
                xy = (2**31-1, -2**31)
            weight = rng.choice((0., .1, .5, 1., 3.))
            complement = bool(i % 2)
            expected = triangle_correction(delta, previous, xy, weight, complement)
            r.write(cfg + 0x30, '<f', weight)
            for address in (0x5ecd28, 0x5ed114):
                initial = rng.randbytes(16)
                r.uc.mem_write(output, initial)
                if address == 0x5ecd28:
                    r.write(0x50ff000, '<4q', *previous, *xy)
                    args = (obj, *first, *second, output, output+4, int(complement))
                else:
                    r.write(0x50ff000, '<2q', *xy)
                    args = (obj, *delta, output, output+4, int(complement), *previous)
                result = r.call(address, *(v & (2**64-1) for v in args))
                self.assertEqual(result, int(expected is not None), (i, hex(address)))
                if expected is None:
                    self.assertEqual(bytes(r.uc.mem_read(output, 16)), initial)
                else:
                    self.assertEqual(r.read(output, '<2i'), expected, (i, hex(address)))
                    self.assertEqual(bytes(r.uc.mem_read(output+8, 8)), initial[8:])

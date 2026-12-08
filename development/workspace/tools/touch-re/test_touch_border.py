import os
import random
import struct
import unittest
from touch_border import border_flags


class BorderTests(unittest.TestCase):
    def test_corner_and_preservation(self):
        self.assertEqual(border_flags((0, 0, 2, 2), (1., 1.), (10, 10), 1.,
                                      0, 0, 0, 5, (0, 0, 0, 0)), (5, (1, 1, 1, 0)))
        self.assertEqual(border_flags((2, 2, 3, 3), (3., 3.), (10, 10), 1.,
                                      0, 0, 0, 5, (2, 3, 4, 5)), (0, (2, 3, 4, 5)))

    def test_seam_and_invalid_bounds(self):
        self.assertEqual(border_flags((0, 5, 2, 6), (1., 5.), (10, 10), 0.,
                                      0, 2, 1, 5, (0, 0, 0, 0)), (1, (0, 1, 0, 1)))
        with self.assertRaises(ValueError):
            border_flags((0, 0, 10, 10), (0., 0.), (10, 10), 1., 0, 0, 0, 5, (0,)*4)


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
class BorderOracleTests(unittest.TestCase):
    def test_random_geometry_and_existing_flags(self):
        from stock_runtime import StockRuntime
        from reference_touch_border_hook import calculate
        r = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        obj, blob, cfg = r.alloc(0x19608), r.alloc(0xb0), r.alloc(8)
        r.write(obj+0x16618, '<Q', cfg)
        rng = random.Random(2026110601)
        for i in range(6000):
            width, height = rng.randrange(2, 100), rng.randrange(2, 100)
            bounds = (*sorted(rng.choices(range(width), k=2)),
                      *sorted(rng.choices(range(height), k=2)))
            x0, x1, y0, y1 = bounds
            if i % 2 == 0:
                x0 = 0
            if i % 3 == 0:
                y1 = height-1
            r.uc.mem_write(blob, rng.randbytes(0xb0))
            r.write(blob+0x30, '<4H', x0, y0, x1, y1)
            r.write(blob+0x24, '<2f', rng.uniform(-1, width), rng.uniform(-1, height))
            r.write(obj+0x16524, '<2H', height, width)
            r.write(obj+0x16580, '<B', i % 3)
            r.write(obj+0x16640, '<I', i % 4)
            r.write(obj+0x16605, '<B', (i//4) % 3)
            r.write(obj+0x165ea, '<H', y0 if i % 2 else y1+1)
            r.write(cfg+4, '<f', rng.uniform(-1, 4))
            expected = bytearray(r.uc.mem_read(blob, 0xb0))
            code, flags = calculate(r, obj, blob)
            struct.pack_into('<I4B', expected, 0x44, code, *flags)
            r.call(0x5dbb4c, obj, blob)
            self.assertEqual(bytes(r.uc.mem_read(blob, 0xb0)), bytes(expected), i)

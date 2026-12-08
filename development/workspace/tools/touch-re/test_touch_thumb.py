import os
import random
import struct
import unittest
from touch_thumb import thumb_scores


class ThumbTests(unittest.TestCase):
    def test_inclusive_bounds_and_kind(self):
        args = ((2, 3., 4.), ((2, 2), (3., 3.), (4., 4.)), 1., 1., 0, 1, 2, (0,)*4)
        self.assertEqual(thumb_scores(*args), [-2.5, -2.5, -2., -2.5])
        self.assertIsNone(thumb_scores(*args[:4], 2, *args[5:]))


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
class ThumbOracleTests(unittest.TestCase):
    def test_random_thresholds(self):
        from stock_runtime import StockRuntime
        from reference_touch_thumb_hook import calculate
        r = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        obj, blob, cfg, tuning = r.alloc(0x19640), r.alloc(0xb0), r.alloc(0xd00), r.alloc(24)
        r.write(obj+0x16608, '<Q', cfg)
        rng = random.Random(2026110603)
        matched = 0
        for i in range(3000):
            r.uc.mem_write(blob, rng.randbytes(0xb0))
            r.write(blob+0x9e, '<H', rng.randrange(10))
            r.write(blob+0x8c, '<2f', rng.uniform(0, 10), rng.uniform(0, 10))
            r.write(blob+0x4c, '<B', 0)
            r.write(blob+0x4e, '<B', i % 3)
            r.write(blob+0x48, '<B', (i//3) % 3)
            r.write(obj+0xc590, '<f', rng.uniform(0, 10))
            low = -1. if i % 2 else 5.
            r.write(tuning, '<5f2B', low, 11., low, 11., low, 0, 10)
            r.write(cfg+0xc86, '<B', rng.randrange(256))
            r.write(cfg+0xc60, '<4i', *(rng.randrange(-100000000, 100000000) for _ in range(4)))
            expected = bytearray(r.uc.mem_read(blob, 0xb0))
            scores = calculate(r, obj, blob, tuning)
            if scores is not None:
                matched += 1
                struct.pack_into('<4f', expected, 0xa0, *scores)
            returned = r.call(0x5e4924, obj, blob, tuning)
            self.assertEqual(returned, int(scores is not None))
            self.assertEqual(bytes(r.uc.mem_read(blob, 0xb0)), bytes(expected), i)
        self.assertGreater(matched, 500)

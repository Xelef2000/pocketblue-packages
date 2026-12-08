import os
import random
import unittest
from touch_halo import halo_feature


class HaloTests(unittest.TestCase):
    def test_large_blob_sentinel(self):
        self.assertEqual(halo_feature((0, 0, 10, 0), 20, 20, 1,
            None, None, 1., .5, 1., (.2, .1), .0001), (0., 100.))


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
class HaloOracleTests(unittest.TestCase):
    def test_blob_memory(self):
        from stock_runtime import StockRuntime
        from reference_touch_halo_hook import calculate
        r = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        obj, heat, blob, cfg = (r.alloc(n) for n in (0x19640, 288*24, 0xb0, 0x110))
        rng = random.Random(2026110711)
        nonzero = 0
        for i in range(3000):
            r.uc.mem_write(obj, bytes(rng.choices((0, 1, 2), weights=(8, 3, 1), k=0x19640)))
            r.uc.mem_write(heat, rng.randbytes(288*24))
            r.uc.mem_write(blob, rng.randbytes(0xb0))
            r.write(obj+0x16608, '<Q', cfg)
            r.write(obj+0x16524, '<2H', 24, 24)
            r.write(obj+0xc590, '<256f', *(rng.uniform(.001, 1.) for _ in range(256)))
            r.write(obj+0xc578, '<f', rng.uniform(.1, 1.))
            r.write(cfg+0xf8, '<3f', rng.uniform(.1, 1.), rng.uniform(0, 1.), rng.uniform(0, 1.))
            x, y = rng.randrange(24), rng.randrange(24)
            r.write(blob+0x30, '<4H', x, y, min(23, x+rng.randrange(12)), min(23, y+rng.randrange(12)))
            r.write(blob+0x41, '<B', rng.choice((1, 2)))
            r.write(blob+0x48, '<B', rng.randrange(3))
            before = bytes(r.uc.mem_read(blob, 0xb0))
            nonzero += calculate(r, obj, heat, blob) != 0
            expected = bytes(r.uc.mem_read(blob, 0xb0))
            r.uc.mem_write(blob, before)
            r.call(0x5dc264, obj, heat, blob)
            self.assertEqual(bytes(r.uc.mem_read(blob, 0xb0)), expected, i)
        self.assertGreater(nonzero, 0)

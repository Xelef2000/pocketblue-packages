import os
import random
import unittest
from touch_peak_saddle import suppress_short_saddles


class SaddleTests(unittest.TestCase):
    def test_tie_and_strict_threshold(self):
        peaks = [(0, 0, 1), (2, 0, 1)]
        self.assertEqual(suppress_short_saddles(peaks, lambda x, y: 1., {4: 1.}), [list(p) for p in peaks])
        self.assertEqual(suppress_short_saddles(peaks, lambda x, y: 1., {4: 2.})[1][2], 0)


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
class SaddleOracleTests(unittest.TestCase):
    def test_random_heat_and_peaks(self):
        from stock_runtime import StockRuntime
        from reference_touch_peak_saddle_hook import calculate
        r = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        obj, heat, blob, cfg = (r.alloc(n) for n in (0x19640, 288*12, 0xb0, 0x100))
        r.write(obj+0x16608, '<Q', cfg)
        rng = random.Random(2026110609)
        for i in range(4000):
            r.uc.mem_write(heat, rng.randbytes(288*12))
            r.uc.mem_write(blob, rng.randbytes(0xb0))
            r.write(obj+0xc590, '<256f', *(rng.uniform(-.5, 2.) for _ in range(256)))
            r.write(cfg+0xd0, '<3f', *(rng.uniform(.5, 3.) for _ in range(3)))
            count = i % 13
            r.write(blob+0x4d, '<B', count)
            for j in range(count):
                r.write(blob+0x50+j*6, '<2HB', rng.randrange(12), rng.randrange(12), rng.randrange(3))
            before = bytes(r.uc.mem_read(blob, 0xb0))
            _, peaks = calculate(r, obj, heat, blob)
            expected = bytearray(before)
            for j, (_, _, flag) in enumerate(peaks):
                expected[0x54+j*6] = flag
            r.call(0x5e3830, obj, heat, blob)
            self.assertEqual(bytes(r.uc.mem_read(blob, 0xb0)), bytes(expected), i)

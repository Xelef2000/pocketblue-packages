import os
import random
import unittest
from touch_long_saddle import suppress_long_saddles


class LongSaddleTests(unittest.TestCase):
    def test_active_flags_ties_and_strict_limit(self):
        peaks = [(0, 0, 1), (3, 0, 1)]
        self.assertEqual(suppress_long_saddles(peaks, lambda x, y: 1., 9, 2.), [list(p) for p in peaks])
        self.assertEqual(suppress_long_saddles(peaks, lambda x, y: 1., 10, 2.)[1][2], 0)
        peaks[0] = (0, 0, 2)
        self.assertEqual(suppress_long_saddles(peaks, lambda x, y: 1., 10, 2.)[1][2], 1)

    def test_rejects_byte_distance_overflow_without_mutating_input(self):
        peaks = [(0, 0, 1), (256, 0, 1)]
        with self.assertRaises(ValueError):
            suppress_long_saddles(peaks, lambda x, y: 1., 65537, 2.)
        self.assertEqual(peaks, [(0, 0, 1), (256, 0, 1)])


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
class LongSaddleOracleTests(unittest.TestCase):
    def test_random_heat_and_peaks(self):
        from stock_runtime import StockRuntime
        from reference_touch_long_saddle_hook import calculate
        r = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        obj, heat, blob, cfg = (r.alloc(n) for n in (0x19640, 288*16, 0xb0, 0x100))
        r.write(obj+0x16608, '<Q', cfg)
        rng = random.Random(2026110701)
        for i in range(4000):
            r.uc.mem_write(heat, rng.randbytes(288*16))
            r.uc.mem_write(blob, rng.randbytes(0xb0))
            r.write(obj+0xc590, '<256f', *(rng.uniform(-.5, 2.) for _ in range(256)))
            r.write(cfg+0xdc, '<if', rng.randrange(-1, 400), rng.uniform(.5, 4.))
            count = i % 13
            r.write(blob+0x4d, '<B', count)
            for j in range(count):
                r.write(blob+0x50+j*6, '<2HB', rng.randrange(16), rng.randrange(16), rng.choice((0, 1, 1, 2)))
            before = bytes(r.uc.mem_read(blob, 0xb0))
            _, peaks = calculate(r, obj, heat, blob)
            expected = bytearray(before)
            for j, (_, _, flag) in enumerate(peaks):
                expected[0x54+j*6] = flag
            r.call(0x5e3a18, obj, heat, blob)
            self.assertEqual(bytes(r.uc.mem_read(blob, 0xb0)), bytes(expected), i)

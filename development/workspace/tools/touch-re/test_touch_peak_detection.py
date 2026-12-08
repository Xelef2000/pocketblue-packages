import os
import random
import unittest
from touch_peak_detection import is_peak, peak_neighbors


class PeakDetectionTests(unittest.TestCase):
    def test_plateaus_and_edges(self):
        values = {(1, 1): 1., (2, 1): 1.}
        signal = lambda x, y: values.get((x, y), .25)
        self.assertEqual(peak_neighbors(1, 1, signal, 4, 4, .125), (3, 1, (2, 1)))
        self.assertTrue(is_peak(1, 1, signal, 4, 4, .125))
        self.assertFalse(is_peak(2, 1, signal, 4, 4, .125))
        values[(3, 1)] = 1.
        self.assertFalse(is_peak(1, 1, signal, 4, 4, .125))
        self.assertTrue(is_peak(0, 0, lambda x, y: 1. if (x, y) == (0, 0) else .25, 4, 4, .125))

    def test_strict_tolerance_boundary(self):
        signal = lambda x, y: 1. if (x, y) == (1, 1) else .875
        self.assertFalse(is_peak(1, 1, signal, 3, 3, .125))
        self.assertTrue(is_peak(1, 1, signal, 3, 3, .0625))


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
class PeakDetectionOracleTests(unittest.TestCase):
    def test_random_heat_and_capacity(self):
        from stock_runtime import StockRuntime
        from reference_touch_peak_detection_hook import calculate
        r = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        obj, heat, blob, cfg = (r.alloc(n) for n in (0x19640, 288*16, 0xb0, 0x100))
        r.write(obj+0x16608, '<Q', cfg)
        rng = random.Random(2026110702)
        for i in range(6000):
            width, height = rng.randrange(1, 17), rng.randrange(1, 17)
            r.write(obj+0x16524, '<2H', height, width)
            r.uc.mem_write(heat, rng.randbytes(288*16))
            r.uc.mem_write(blob, rng.randbytes(0xb0))
            # Discrete values deliberately exercise exact ties and plateaus.
            r.write(obj+0xc590, '<256f', *(rng.randrange(2, 17)/8 for _ in range(256)))
            r.write(cfg+0xcc, '<f', rng.choice((0., .0625, .125, .1875)))
            count = i % 13
            r.write(blob+0x4d, '<B', count)
            x, y = rng.randrange(width), rng.randrange(height)
            packed = x | (y << 16)
            expected = bytearray(r.uc.mem_read(blob, 0xb0))
            if calculate(r, obj, heat, packed) and count < 10:
                import struct
                expected[0x4d] = count+1
                struct.pack_into('<2HB', expected, 0x50+count*6, x, y, 1)
            r.call(0x5dbf58, obj, heat, blob, packed)
            self.assertEqual(bytes(r.uc.mem_read(blob, 0xb0)), bytes(expected), i)

import os
import random
import struct
import unittest
from touch_geometry import f32
from touch_blob_radius import blob_radius, profile_radius


class BlobRadiusTests(unittest.TestCase):
    def test_uniform_profiles_and_fallback(self):
        heat, weights = [bytes([1]*4)]*3, [1.]*256
        self.assertEqual(profile_radius(heat, (0, 0, 3, 2), weights, 2., 1., True), 4.)
        self.assertEqual(profile_radius(heat, (0, 0, 3, 2), weights, 2., 1., False), 3.)
        self.assertEqual(blob_radius(2., 5, 0, (), (), (), (), 0.), 4.5)
        self.assertEqual(blob_radius(2., 6, 0, (), (), (), (), 0.), 2.)
        self.assertEqual(blob_radius(2., 6, 1, (), (), (), (), 0.), 4.5)

    def test_signed_weights_and_invalid_profile(self):
        weights = [-1., 2.]+[1.]*254
        self.assertEqual(profile_radius([bytes([0, 1])], (0, 0, 1, 0), weights, 2., 1., True), .5)
        with self.assertRaises(ValueError):
            profile_radius([bytes([0])], (0, 0, 0, 0), [0.]*256, 2., 1., True)


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
class BlobRadiusOracleTests(unittest.TestCase):
    def test_random_bounds_codes_and_overrides(self):
        from stock_runtime import StockRuntime
        r = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        obj, image, blob, cfg = r.alloc(0x19608), r.alloc(288*10), r.alloc(0xb0), r.alloc(8)
        r.write(obj+0x19600, '<Q', cfg)
        rng = random.Random(2026110504)
        for i in range(4000):
            heat = [rng.randbytes(12) for _ in range(10)]
            for y, row in enumerate(heat):
                r.uc.mem_write(image+y*288, row)
            weights = [f32(rng.uniform(.01, 2.)) for _ in range(256)]
            pitches = tuple(f32(rng.uniform(.2, 6.)) for _ in range(2))
            gain = f32(rng.uniform(.1, 1.))
            x0, x1 = sorted(rng.sample(range(12), 2))
            y0, y1 = sorted(rng.sample(range(10), 2))
            if i % 7 == 0:
                x1, y1 = x0, y0
            bounds = (x0, y0, x1, y1)
            border, forced, previous = i % 9, (i//9) % 3, f32(rng.uniform(.1, 10.))
            r.write(obj+0xc590, '<256f', *weights)
            r.write(obj+0x165d0, '<2f', *pitches)
            r.write(cfg+4, '<f', gain)
            r.uc.mem_write(blob, rng.randbytes(0xb0))
            r.write(blob+0x30, '<4H', *bounds)
            r.write(blob+0x44, '<I', border)
            r.write(blob+0x4b, '<B', forced)
            r.write(blob+0x2c, '<f', previous)
            expected = bytearray(r.uc.mem_read(blob, 0xb0))
            radius = blob_radius(previous, border, forced, heat, bounds, weights, pitches, gain)
            struct.pack_into('<f', expected, 0x2c, radius)
            r.call(0x5dbca4, obj, image, blob)
            self.assertEqual(bytes(r.uc.mem_read(blob, 0xb0)), bytes(expected), (i, border, bounds))

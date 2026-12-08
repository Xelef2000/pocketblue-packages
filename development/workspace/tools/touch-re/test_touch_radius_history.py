import os
import random
import struct
import unittest
from touch_geometry import f32
from touch_radius_history import update_radius


class RadiusHistoryTests(unittest.TestCase):
    def test_transitions(self):
        self.assertEqual(update_radius(5., 3., .5, 0, 0, 0), (3., 1))
        self.assertEqual(update_radius(5., 3., .5, 0, 1, 0), (3., 0))
        self.assertEqual(update_radius(5., 3., .5, 4, 1, 1), (5., 1))
        self.assertEqual(update_radius(5., 3., .5, 4, 0, 1), (4., 1))
        self.assertEqual(update_radius(5., 3., .5, 4, 2, 0), (4., 1))

    def test_invalid(self):
        with self.assertRaises(ValueError):
            update_radius(5., 3., 1.1, 1, 0, 0)
        with self.assertRaises(ValueError):
            update_radius(5., 3., .1, 65536, 0, 0)


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
class RadiusHistoryOracleTests(unittest.TestCase):
    def test_stateful_random_sequences(self):
        from stock_runtime import StockRuntime
        r = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        obj, track, blob, cfg = r.alloc(0x19608), r.alloc(0x260), r.alloc(0xb0), r.alloc(4)
        r.write(obj+0x19600, '<Q', cfg)
        rng = random.Random(2026110503)
        for trial in range(100):
            radius, retained = f32(rng.uniform(0., 10.)), rng.choice((0, 1, 2))
            for age in range(60):
                measured, alpha = f32(rng.uniform(0., 10.)), f32(rng.choice((0., .1, .5, 1.)))
                edge = rng.choice((0, 1, 2))
                r.uc.mem_write(track, rng.randbytes(0x260))
                r.uc.mem_write(blob, rng.randbytes(0xb0))
                r.write(cfg, '<f', alpha)
                r.write(track+0x18, '<f', radius)
                r.write(track+0x258, '<B', retained)
                r.write(track+0x252, '<H', age)
                r.write(blob+0x2c, '<f', measured)
                r.write(blob+0x49, '<B', edge)
                before = bytearray(r.uc.mem_read(track, 0x260))
                blob_before = bytes(r.uc.mem_read(blob, 0xb0))
                radius, retained = update_radius(radius, measured, alpha, age, edge, retained)
                struct.pack_into('<f', before, 0x18, radius)
                before[0x258] = retained
                r.call(0x5e7cf8, obj, track, blob)
                self.assertEqual(bytes(r.uc.mem_read(track, 0x260)), bytes(before), (trial, age))
                self.assertEqual(bytes(r.uc.mem_read(blob, 0xb0)), blob_before)

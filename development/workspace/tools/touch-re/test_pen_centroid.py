"""Tail-centroid oracle checks with synthetic inputs only."""
import math
import os
import random
import struct
import unittest
from pen_centroid import tail_centroid


class CentroidTests(unittest.TestCase):
    def test_symmetry_and_empty_signal(self):
        self.assertEqual(tail_centroid([1, 4, 9, 4, 1], 12), 12)
        self.assertTrue(math.isnan(tail_centroid([7] * 5, 0)))
        self.assertEqual(tail_centroid(None, 0), -1)

    def test_invalid(self):
        for values, centre in (([1]*4, 0), ([-1]*5, 0), ([1]*5, 128)):
            with self.assertRaises(ValueError):
                tail_centroid(values, centre)


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private stock library not supplied')
class StockCentroidTests(unittest.TestCase):
    def test_replay_bridge(self):
        from stock_runtime import StockRuntime
        from reference_centroid_hook import install_reference_centroid
        from unicorn import arm64_const as arm
        r = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        data = r.alloc(36)
        stats = install_reference_centroid(r)
        for values, centre, null in (([1, 4, 9, 4, 1], -12, False),
                                     ([7] * 5, 127, False),
                                     ([1] * 5, -128, True)):
            r.write(data, '<9I', 123, 456, *values, 789, 987)
            r.uc.reg_write(arm.UC_ARM64_REG_Q0, (1 << 128) - 1)
            r.call(0x674c88, 0, 0 if null else data, centre & 255)
            bits = r.uc.reg_read(arm.UC_ARM64_REG_Q0)
            self.assertEqual(bits >> 64, 0)
            actual = struct.unpack('<d', struct.pack('<Q', bits))[0]
            expected = tail_centroid(None if null else values, centre)
            if math.isnan(expected):
                self.assertTrue(math.isnan(actual))
            else:
                self.assertEqual(actual, expected)
        self.assertEqual(stats, {'calls': 3, 'null_inputs': 1, 'nan_outputs': 1})

    def test_differential(self):
        from stock_runtime import StockRuntime
        from unicorn import arm64_const as arm
        r = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        data = r.alloc(36)
        rng = random.Random(31017)
        for index in range(6000):
            values = [rng.randrange(1 << 32) for _ in range(5)]
            if index % 13 == 0:
                values = [rng.choice((0, 1, 0xffffffff))] * 5
            centre = rng.randrange(-128, 128)
            r.write(data, '<9I', 123, 456, *values, 789, 987)
            null = index % 31 == 0
            r.call(0x674c88, 0, 0 if null else data, centre & 255)
            bits = r.uc.reg_read(arm.UC_ARM64_REG_D0)
            actual = struct.unpack('<d', struct.pack('<Q', bits))[0]
            expected = tail_centroid(None if null else values, centre)
            if math.isnan(expected):
                self.assertTrue(math.isnan(actual), index)
            else:
                self.assertEqual(bits, struct.unpack('<Q', struct.pack('<d', expected))[0], index)

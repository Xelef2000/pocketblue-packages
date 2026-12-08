import math
import os
import random
import struct
import unittest
from pen_active_centroid import active_centroids


class ActiveCentroidTests(unittest.TestCase):
    def test_empty_and_invalid(self):
        a = [[1] * 9] * 2
        self.assertEqual(active_centroids(a, (0, 0), (4, 4), (1, 1)), (-1., -1.))
        self.assertTrue(all(math.isnan(v) for v in active_centroids(a, (0, 0), (4, 4), (1, 1), True)))
        with self.assertRaises(ValueError):
            active_centroids(a, (128, 0), (4, 4), (1, 1))


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private stock library not supplied')
class StockActiveCentroidTests(unittest.TestCase):
    def test_differential_and_bridge(self):
        from stock_runtime import StockRuntime
        from reference_active_centroid_hook import install_reference_active_centroids
        from unicorn import arm64_const as arm
        r = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        candidate = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        stats = install_reference_active_centroids(candidate)
        pointers = []
        for runtime in (r, candidate):
            pointers.append(tuple(runtime.alloc(n) for n in (0xe00, 0x1000, 16, 2, 8)))
        self.assertEqual(*pointers)
        obj, config, output, centre_ptr, vendor = pointers[0]

        def power(*unused):
            values = [struct.unpack('<d', struct.pack('<Q', r.uc.reg_read(reg)))[0]
                      for reg in (arm.UC_ARM64_REG_D0, arm.UC_ARM64_REG_D1)]
            r.uc.reg_write(arm.UC_ARM64_REG_D0, struct.unpack('<Q', struct.pack('<d', math.pow(*values)))[0])
            return None

        # Shared pow isolates stage arithmetic; it is not Android libm parity.
        r.callbacks['pow'] = power
        rng = random.Random(667744)
        for i in range(6000):
            arrays = [[rng.randrange(1 << 32) for _ in range(9)] for _ in range(2)]
            if i % 17 == 0:
                arrays = [[rng.choice((0, 1, 0xffffffff))] * 9 for _ in range(2)]
            centres = [rng.randrange(-128, 128) for _ in range(2)]
            peaks = [rng.choice((0, 1, 4, 7, 8, 255)) for _ in range(2)]
            powers = [rng.choice((0., .5, 1., 1.7, 2., 3.2, 8.)) for _ in range(2)]
            alternate, enabled, process, flag = (rng.randrange(2), rng.randrange(2), rng.choice((0, 1, 5)), rng.randrange(2))
            selector = rng.randrange(8)
            vendor_arg = 0 if i % 11 == 0 else vendor
            for runtime in (r, candidate):
                runtime.write(obj + 0x10, '<Q', config)
                runtime.write(obj + 0xf0, '<I', selector)
                runtime.write(config + selector * 8 + 0x118, '<2f', *powers)
                data = obj + (0x1f8 if alternate else 0x168)
                runtime.write(data, '<18I', *arrays[0], *arrays[1])
                runtime.write(centre_ptr, '<2b', *centres)
                runtime.write(obj + 0xd2c, '<2B', *peaks)
                runtime.write(vendor + 6, '<B', flag)
                runtime.call(0x66ccd4, obj, output, centre_ptr, alternate, enabled, process, vendor_arg)
            for actual, expected in zip(r.read(output, '<2Q'), candidate.read(output, '<2Q')):
                value = struct.unpack('<d', struct.pack('<Q', actual))[0]
                if math.isnan(value):
                    self.assertTrue(math.isnan(struct.unpack('<d', struct.pack('<Q', expected))[0]))
                else:
                    self.assertEqual(actual, expected, i)
        self.assertEqual(stats['calls'], 6000)
        self.assertGreater(stats['tail_calls'], 0)
        self.assertGreater(stats['three_sample_calls'], 0)

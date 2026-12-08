import os
import random
import unittest
from pen_boundary_crop import crop_boundary


class BoundaryCropTests(unittest.TestCase):
    def test_boundary_history_can_freeze_tangential_position(self):
        self.assertEqual(crop_boundary((8364, 17465), (6910, 17456),
                         (0, 12020, 0, 17456), 2, 0, 100,
                         started=True, prediction_enabled=True, previous_valid=True),
                         ((6910, 17456), 2, 0, False))

    def test_invalid_bounds(self):
        with self.assertRaises(ValueError):
            crop_boundary((0, 0), (0, 0), (1, 0, 0, 1), 2, 0, 0,
                          started=True, prediction_enabled=False, previous_valid=True)


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
class StockBoundaryCropTests(unittest.TestCase):
    def test_differential(self):
        from stock_runtime import StockRuntime
        from reference_boundary_crop_hook import install_reference_boundary_crop
        r = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        replacement = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        stats = install_reference_boundary_crop(replacement)
        obj, cfg, report, physical = (r.alloc(n) for n in (0x120, 64, 0xc8, 16))
        self.assertEqual(tuple(replacement.alloc(n) for n in (0x120, 64, 0xc8, 16)),
                         (obj, cfg, report, physical))
        rng = random.Random(579_770)
        for i in range(8000):
            bounds = (0, rng.randrange(10, 20000), 0, rng.randrange(10, 20000))
            xy = tuple(rng.randint(-2000, 22000) for _ in range(2))
            previous = tuple(rng.randint(-2000, 22000) for _ in range(2))
            if i % 9 == 0:
                previous = (xy[0], previous[1])
            if i % 11 == 0:
                previous = (previous[0], xy[1])
            category = rng.randrange(6)
            inner, outer = (rng.randint(-500, 500) for _ in range(2))
            started, prediction, valid = (rng.randrange(2) for _ in range(3))
            if i % 3 == 0:
                inner, outer = 0, 100
                started, valid, category = 1, 1, 2
                xy = (rng.randrange(bounds[1] + 1), bounds[3] + rng.randrange(1, 100))
                previous = (rng.randrange(bounds[1] + 1), rng.randrange(bounds[3] + 1))
            r.uc.mem_write(obj, bytes(0x120))
            r.uc.mem_write(report, bytes(0xc8))
            r.write(obj + 8, '<Q', cfg)
            r.write(obj + 0x22, '<BB', started, 173)
            r.write(obj + 0x30, '<ii', *previous)
            r.write(obj + 0x109, '<B', valid)
            r.write(cfg + 0xe, '<hh', outer, inner)
            r.write(cfg + 0x1c, '<B', prediction)
            r.write(report, '<ii', *xy)
            r.write(report + 0xa8, '<I', category)
            r.write(physical, '<4i', *bounds)
            expected = crop_boundary(xy, previous, bounds, category, inner, outer,
                                     started=started, prediction_enabled=prediction,
                                     previous_valid=valid)
            for pointer, length in ((obj, 0x120), (cfg, 64), (report, 0xc8), (physical, 16)):
                replacement.uc.mem_write(pointer, bytes(r.uc.mem_read(pointer, length)))
            mask = r.call(0x5f7b70, obj, report, physical) & 0xffffffff
            self.assertEqual(replacement.call(0x5f7b70, obj, report, physical) & 0xffffffff, mask)
            actual = (r.read(report, '<ii'), r.read(report + 0xa8, '<I')[0], mask,
                      r.read(obj + 0x22, '<BB') == (0, 0))
            self.assertEqual(actual, expected, (i, xy, previous, bounds, inner, outer))
            for pointer, length in ((obj, 0x120), (cfg, 64), (report, 0xc8), (physical, 16)):
                self.assertEqual(bytes(r.uc.mem_read(pointer, length)),
                                 bytes(replacement.uc.mem_read(pointer, length)), i)
        self.assertEqual(stats['calls'], 8000)
        self.assertGreater(stats['changed_xy'], 2000)

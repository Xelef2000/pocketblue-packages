import os
import random
import unittest
from pen_interpolation_correction import InterpolationCorrection, norm32, round_away


class CorrectionTests(unittest.TestCase):
    def test_rounding_and_overflow(self):
        self.assertEqual([round_away(v) for v in (-1.5, -.5, .5, 1.5)], [-2, -1, 1, 2])
        self.assertNotEqual(norm32((50000, 0)), norm32((50000, 0)))  # wrapped negative -> NaN

    def test_hold_and_clear(self):
        args = dict(category=1, report_state=7, valid=0, hold=0, xy=(1, 2),
                    correction=(3, 4), methods=(1, 1), previous_mode=0,
                    prior_category=0, weight=1.)
        state = InterpolationCorrection(previous=(-13, 0))
        self.assertEqual(state.update(mode=1, **args), ((-13, 0), 1, 1))
        self.assertEqual(state.update(mode=2, **args), ((0, 0), 0, 0))

    def test_limiter_boundaries_and_invalid_state(self):
        args = dict(category=2, report_state=7, valid=1, hold=0, xy=(0, 0),
                    methods=(1, 1), mode=0, previous_mode=0, prior_category=1,
                    weight=0.)
        for distance in (5, 6, 299, 300):
            state = InterpolationCorrection()
            result = state.update(correction=(distance, 0), **args)
            self.assertEqual(result[0], (0 if 5 < distance < 300 else distance, 0))
        state = InterpolationCorrection()
        before = state.__dict__.copy()
        with self.assertRaises(ValueError):
            state.update(correction=(0, 0), **dict(args, mode=99))
        self.assertEqual(state.__dict__, before)


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
class OracleTests(unittest.TestCase):
    def test_full_object_and_report(self):
        from stock_runtime import StockRuntime
        from reference_interpolation_correction_hook import install_reference_interpolation_correction
        stock = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        reference = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        stats = install_reference_interpolation_correction(reference)
        allocations = [(r.alloc(0x180), r.alloc(0x100), r.alloc(0x40)) for r in (stock, reference)]
        self.assertEqual(allocations[0], allocations[1])
        obj, report, cfg = allocations[0]
        rng = random.Random(20261103)
        for i in range(6000):
            state = bytearray(rng.randbytes(0x180))
            data = bytearray(rng.randbytes(0x100))
            pairs = [tuple(rng.randint(-10000, 10000) for _ in range(2)) for _ in range(5)]
            if i % 3 == 0:
                pairs[4] = (pairs[0][0] + rng.choice((0, 5, 6, 299, 300)), pairs[0][1])
                pairs[3] = (pairs[2][0] + rng.randint(-5, 5), pairs[2][1])
            if i % 17 == 0:
                pairs[3] = (2**31-1, -2**31)
            mode, previous_mode = rng.randrange(3), rng.randrange(3)
            category, prior = rng.randrange(7), rng.randrange(7)
            report_state = rng.choice((0, 6, 7, 8, 11, 0xffffffff))
            methods = tuple(rng.randrange(4) for _ in range(2))
            old_methods = methods if i % 2 else tuple(rng.randrange(4) for _ in range(2))
            valid, hold, weight = rng.choice((0, 1, 255)), rng.randrange(256), rng.choice((0., .1, .5, 1., 3.))
            for r in (stock, reference):
                r.uc.mem_write(obj, bytes(state)); r.uc.mem_write(report, bytes(data))
                r.write(obj, '<Q', cfg); r.write(cfg + 0x30, '<f', weight)
                r.write(obj + 0xc0, '<2i', *pairs[0]); r.write(obj + 0xa8, '<2i', *pairs[1])
                r.write(obj + 0xd8, '<2i', *pairs[2]); r.write(obj + 0xe0, '<2I', *old_methods)
                r.write(obj + 0x100, '<2I', previous_mode, mode); r.write(obj + 0xa0, '<I', prior)
                r.write(report, '<2i', *pairs[3]); r.write(report + 0x24, '<2i', *pairs[4])
                r.write(report + 0x8c, '<2I', *methods); r.write(report + 0xa0, '<I', report_state)
                r.write(report + 0xa8, '<I', category); r.write(report + 0xb6, '<2B', valid, hold)
                r.call(0x5ec9fc, obj, report)
            self.assertEqual(bytes(stock.uc.mem_read(obj, 0x180)), bytes(reference.uc.mem_read(obj, 0x180)), i)
            self.assertEqual(bytes(stock.uc.mem_read(report, 0x100)), bytes(reference.uc.mem_read(report, 0x100)), i)
        self.assertEqual(stats['calls'], 6000)

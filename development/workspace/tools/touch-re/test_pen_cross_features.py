import os
import random
import unittest
from pen_cross_features import cross_features


class CrossFeaturesTests(unittest.TestCase):
    def test_symmetric(self):
        self.assertEqual(cross_features([1., 2., 3., 2., 1.], [1., 2., 3., 4., 5., 4., 3., 2., 1.]), (0.,)*18)

    def test_guards(self):
        for tip in ([1.]*4, [float('inf')]*5, [1e7]*5):
            with self.assertRaises(ValueError):
                cross_features(tip, [1.]*9)


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private stock library not supplied')
class StockCrossFeaturesTests(unittest.TestCase):
    def test_differential(self):
        from stock_runtime import StockRuntime
        from reference_cross_features_hook import install_reference_cross_features
        stock = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        replacement = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        stats = install_reference_cross_features(replacement)
        pointers = tuple(stock.alloc(n) for n in (40, 72, 160))
        self.assertEqual(pointers, tuple(replacement.alloc(n) for n in (40, 72, 160)))
        tip, ring, output = pointers
        rng = random.Random(0x671b40)
        for case in range(6000):
            t = [rng.uniform(-1000, 1000) for _ in range(5)]
            r = [rng.uniform(-1000, 1000) for _ in range(9)]
            if case % 11 == 0:
                r = [rng.choice((0., -0., 1., float('nan'))) for _ in range(9)]
            for runtime in (stock, replacement):
                runtime.write(tip, '<5d', *t)
                runtime.write(ring, '<9d', *r)
                runtime.uc.mem_write(output, bytes([0x5a])*160)
                runtime.call(0x671b40, 0, tip, ring, output+8)
            for pointer, length in ((tip, 40), (ring, 72), (output, 160)):
                self.assertEqual(bytes(stock.uc.mem_read(pointer, length)),
                                 bytes(replacement.uc.mem_read(pointer, length)), case)
        self.assertEqual(stats['calls'], 6000)

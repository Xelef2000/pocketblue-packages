import math
import os
import random
import struct
import unittest
from pen_ring_features import alternate_ring, normalize_ring


class RingFeaturesTests(unittest.TestCase):
    def test_uniform_and_trailing(self):
        self.assertEqual(normalize_ring([4]*18 + [49]), (1.,)*18 + (7.,))

    def test_silence(self):
        values = normalize_ring([0]*9 + [4]*10)
        self.assertTrue(all(math.isnan(v) for v in values[:9]))
        self.assertEqual(values[9:], (1.,)*9 + (2.,))

    def test_selection_and_guards(self):
        for first in range(10):
            for second in range(10):
                self.assertEqual(alternate_ring((first, second)), first in (6, 7) or second in (6, 7))
        for samples in ([0]*18, [-1]*19, [2**32]*19):
            with self.assertRaises(ValueError):
                normalize_ring(samples)
        with self.assertRaises(ValueError):
            alternate_ring((-1, 0))


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private stock library not supplied')
class StockRingFeaturesTests(unittest.TestCase):
    def test_differential(self):
        from stock_runtime import StockRuntime
        from reference_ring_features_hook import install_reference_ring_features
        stock = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        replacement = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        aux = stock.alloc(0xf00)
        self.assertEqual(replacement.alloc(0xf00), aux)
        stats = install_reference_ring_features(replacement)
        rng = random.Random(672780)
        for case in range(6000):
            data = bytearray(rng.randbytes(0xf00))
            methods = tuple(rng.choice((0, 1, 5, 6, 7, 8, 0xffffffff)) for _ in range(2))
            struct.pack_into('<2I', data, 0xe4c, *methods)
            for offset in (0x788, 0x818):
                values = [rng.randrange(2**32) for _ in range(19)]
                if case % 5 == 0:
                    values = [rng.choice((0, 1, 4, 2**32-1)) for _ in range(19)]
                if case % 7 == 0:
                    values[:9] = [0]*9
                if case % 11 == 0:
                    values[9:18] = [0]*9
                struct.pack_into('<19I', data, offset, *values)
            for runtime in (stock, replacement):
                runtime.uc.mem_write(aux, bytes(data))
                runtime.call(0x672780, 0, aux)
            self.assertEqual(bytes(stock.uc.mem_read(aux, 0xf00)),
                             bytes(replacement.uc.mem_read(aux, 0xf00)), case)
        self.assertEqual(stats['calls'], 6000)
        self.assertGreater(stats['alternate'], 0)
        self.assertGreater(stats['silent_axes'], 0)

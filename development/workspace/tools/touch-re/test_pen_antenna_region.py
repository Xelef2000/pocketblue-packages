import os
import random
import unittest

from pen_antenna_region import region_index


class AntennaRegionTests(unittest.TestCase):
    def test_bounds(self):
        self.assertEqual(region_index(0, 0, [1, 0], [[7], []]), 7)
        self.assertEqual(region_index(0, 1, [1, 0], [[7], []]), 255)
        self.assertEqual(region_index(1, 0, [1, 0], [[7], []]), 255)
        with self.assertRaises(ValueError):
            region_index(2, 0, [0, 0], [[], []])
        with self.assertRaises(ValueError):
            region_index(0, 0, [2, 0], [[1], []])

    @unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
    def test_stock_lookup_and_substitution(self):
        from stock_runtime import StockRuntime
        from reference_antenna_region_hook import install_reference_antenna_region
        stock = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        replacement = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        stats = install_reference_antenna_region(replacement)
        pointers = [runtime.alloc(512) for runtime in (stock, replacement)]
        self.assertEqual(*pointers)
        table = pointers[0]
        rng = random.Random(0x68633c)
        for case in range(2000):
            counts = [rng.randrange(257), rng.randrange(257)]
            tables = [[rng.randrange(256) for _ in range(count)] for count in counts]
            axis, antenna = case % 2, rng.randrange(256)
            for runtime in (stock, replacement):
                runtime.write(runtime.read(0xc2e258, '<Q')[0], '<2H', *counts)
                runtime.write(runtime.read(0xc2e970, '<Q')[0], '<2Q', table, table+256)
                for index, values in enumerate(tables):
                    if values:
                        runtime.uc.mem_write(table+index*256, bytes(values))
                actual = runtime.call(0x68633c, axis, antenna)
                self.assertEqual(actual, region_index(axis, antenna, counts, tables), case)
        self.assertEqual(stats['calls'], 2000)

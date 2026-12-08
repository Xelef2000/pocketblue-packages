import os
import random
import unittest
from pen_border import antenna_near_border


class BorderTests(unittest.TestCase):
    def test_overlap_flip_and_invalid_region(self):
        self.assertEqual(antenna_near_border(0, 5, 20, [(0, 10, 0, 10)], 0, ()), (True, 0))
        self.assertEqual(antenna_near_border(0, 5, 20, [(0, 10, 0, 10)], 0, (), (1, 0), 1), (True, 1))
        self.assertEqual(antenna_near_border(1, 20, 1, [(0, 10, 0, 10)]*2, 1, ()), (False, None))
        with self.assertRaises(ValueError):
            antenna_near_border(2, 5, 1, [(0, 10, 0, 10)], 0, ())


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private stock library not supplied')
class StockBorderTests(unittest.TestCase):
    def test_differential_and_bridge(self):
        from stock_runtime import StockRuntime
        from reference_border_hook import install_reference_border
        stock = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        candidate = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        stats = install_reference_border(candidate)
        pointers = [tuple(r.alloc(n) for n in (0xc00, 256, 256, 4)) for r in (stock, candidate)]
        self.assertEqual(*pointers)
        obj, bounds, table, output = pointers[0]
        rng = random.Random(6725)
        for i in range(8000):
            regions = [tuple(rng.randrange(256) for _ in range(4)) for _ in range(rng.randrange(1, 5))]
            axis, antenna, margin = rng.randrange(2), rng.randrange(256), rng.choice((0, 1, 2, 127, 255))
            stitched = rng.choice((0, 1, 2))
            lookup = bytes(rng.choice((255, *range(len(regions)))) for _ in range(rng.randrange(257)))
            flips, swap = (rng.choice((0, 1, 255)), rng.choice((0, 1, 255))), rng.choice((0, 1, 255))
            out_arg = output if i % 7 else 0
            expected = antenna_near_border(axis, antenna, margin, regions, stitched, lookup, flips, swap)
            for r in (stock, candidate):
                r.write(obj + 0x240, '<I', len(regions))
                r.write(obj + 0x248, '<Q', bounds)
                r.write(obj + 0x254, '<I', stitched)
                r.write(obj + 0xb6e, '<3B', *flips, swap)
                for j, region in enumerate(regions):
                    r.write(bounds + j*8 + 4, '<4B', *region)
                counts = r.read(0xc2e258, '<Q')[0]
                tables = r.read(0xc2e970, '<Q')[0]
                r.write(counts + 2, '<H', len(lookup))
                r.write(tables + 8, '<Q', table)
                if lookup:
                    r.uc.mem_write(table, lookup)
                r.write(output, '<I', 0x12345678)
            actual = stock.call(0x6725fc, obj, axis, antenna, margin, out_arg)
            replaced = candidate.call(0x6725fc, obj, axis, antenna, margin, out_arg)
            self.assertEqual(actual, int(expected[0]), (i, axis, regions, antenna, margin))
            self.assertEqual(actual, replaced)
            want = expected[1] if out_arg and expected[1] is not None else 0x12345678
            self.assertEqual(stock.read(output, '<I')[0], want, i)
            self.assertEqual(candidate.read(output, '<I')[0], want, i)
            self.assertEqual(bytes(stock.uc.mem_read(obj, 0xc00)), bytes(candidate.uc.mem_read(obj, 0xc00)))
        self.assertEqual(stats['calls'], 8000)
        self.assertGreater(stats['invalid_region'], 0)
        self.assertGreater(stats['stitched_lookup'], 0)

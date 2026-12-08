import os
import random
import unittest
from pen_model_area import model_area, near_edge_model


class ModelAreaTests(unittest.TestCase):
    def test_bands(self):
        regions = [(0, 40, 0, 40)]
        self.assertEqual(model_area((0, 20), (20, 20), regions), 2)
        self.assertEqual(model_area((1, 20), (20, 20), regions), 1)
        self.assertEqual(model_area((3, 20), (1, 20), regions), 1)
        self.assertEqual(model_area((3, 20), (20, 20), regions), 0)
        self.assertEqual(model_area((4, 20), (1, 20), regions), 0)

    def test_near_edge_priority(self):
        regions = [(0, 40, 0, 40)]
        self.assertEqual(near_edge_model((20, 0), (40, 20), regions), (2, 2))
        self.assertEqual(near_edge_model((20, 0), (20, 20), regions), (3, 1))
        self.assertEqual(near_edge_model((20, 20), (20, 20), regions), (2, 4))


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private stock library not supplied')
class StockModelAreaTests(unittest.TestCase):
    def test_differential(self):
        from stock_runtime import StockRuntime
        from reference_model_area_hook import install_reference_model_area
        stock = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        replacement = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        stats = install_reference_model_area(replacement)
        edge_stats = install_reference_model_area(replacement, near_edge=True)
        obj, aux, bounds, table, output = (stock.alloc(n) for n in (0xc00, 0xf00, 256, 256, 4))
        self.assertEqual(tuple(replacement.alloc(n) for n in (0xc00, 0xf00, 256, 256, 4)),
                         (obj, aux, bounds, table, output))
        rng = random.Random(679020)
        classes = set()
        for i in range(12000):
            regions = [tuple(rng.randrange(256) for _ in range(4)) for _ in range(rng.randrange(1, 5))]
            stitched = rng.choice((0, 1, 2))
            lookup = bytes(rng.choice((255, *range(len(regions)))) for _ in range(rng.randrange(257)))
            current = tuple(rng.choice((rng.randrange(256), regions[0][a*2], regions[0][a*2+1],
                                        (regions[0][a*2]+rng.randrange(5)) & 255)) for a in (0, 1))
            reference = tuple(rng.choice((rng.randrange(256), regions[0][a*2], regions[0][a*2+1])) for a in (0, 1))
            bases = tuple(rng.randrange(256) for _ in range(2))
            offsets = tuple((current[a]-bases[a]+4) & 255 for a in (0, 1))
            stock.write(obj + 0x240, '<I', len(regions))
            stock.write(obj + 0x248, '<Q', bounds)
            stock.write(obj + 0x254, '<I', stitched)
            flips = tuple(rng.choice((0, 1, 255)) for _ in range(2))
            swap = rng.choice((0, 1, 255))
            stock.write(obj + 0xb6e, '<3B', *flips, swap)
            for j, region in enumerate(regions):
                stock.write(bounds + j*8 + 4, '<4B', *region)
            counts = stock.read(0xc2e258, '<Q')[0]
            tables = stock.read(0xc2e970, '<Q')[0]
            stock.write(counts+2, '<H', len(lookup))
            stock.write(tables+8, '<Q', table)
            if lookup:
                stock.uc.mem_write(table, lookup)
            stock.write(aux+0xe54, '<2B', *bases)
            stock.write(aux+0xe60, '<2B', *offsets)
            stock.write(aux+0xe64, '<2B', *reference)
            stock.write(output, '<I', 0x12345678)
            stock.write(aux+0xe70, '<I', 0x87654321)
            before = bytes(stock.uc.mem_read(aux, 0xf00))
            for ptr, length in ((obj, 0xc00), (aux, 0xf00), (bounds, 256), (table, 256), (output, 4),
                                (counts, 4), (tables, 16)):
                replacement.uc.mem_write(ptr, bytes(stock.uc.mem_read(ptr, length)))
            expected = model_area(current, reference, regions, stitched, lookup)
            stock.call(0x67f020, obj, aux, output)
            replacement.call(0x67f020, obj, aux, output)
            for ptr, length in ((obj, 0xc00), (aux, 0xf00), (output, 4)):
                self.assertEqual(bytes(stock.uc.mem_read(ptr, length)),
                                 bytes(replacement.uc.mem_read(ptr, length)), i)
            self.assertEqual(stock.read(output, '<I')[0], expected,
                             (i, current, reference, regions, stitched))
            self.assertEqual(stock.read(aux+0xe70, '<I')[0], expected, i)
            after = bytes(stock.uc.mem_read(aux, 0xf00))
            self.assertEqual(before[:0xe70]+before[0xe74:], after[:0xe70]+after[0xe74:], i)
            classes.add(expected)
            edge_model, border = near_edge_model(current, reference, regions, stitched, lookup, flips, swap)
            self.assertEqual(stock.call(0x67f3b4, obj, aux), edge_model, i)
            self.assertEqual(replacement.call(0x67f3b4, obj, aux), edge_model, i)
            self.assertEqual(stock.read(aux+0xe6c, '<I')[0], border, i)
            self.assertEqual(bytes(stock.uc.mem_read(aux, 0xf00)),
                             bytes(replacement.uc.mem_read(aux, 0xf00)), i)
        self.assertEqual(classes, {0, 1, 2})
        self.assertEqual(stats['calls'], 12000)
        self.assertEqual(edge_stats['calls'], 12000)

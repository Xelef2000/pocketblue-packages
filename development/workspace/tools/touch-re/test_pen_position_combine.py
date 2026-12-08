import os
import random
import struct
import unittest
from pen_position_combine import combine_position
from pen_border import antenna_near_border


class CombineTests(unittest.TestCase):
    def test_subtractive_border_preserves_candidate(self):
        out, row = combine_position(4, (100., 200.), (2., 3.), (0., 0.), (10., 20.),
                                    4, near_borders=((True, 2), (True, 1)))
        self.assertEqual(out, (8., 23.))
        self.assertEqual(row, (2., 23.))

    def test_guard(self):
        with self.assertRaises(ValueError):
            combine_position(0, (float('nan'), 0), (0, 0), (0, 0), (0, 0), 0)


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private stock library not supplied')
class StockCombineTests(unittest.TestCase):
    def test_differential_finite_arithmetic(self):
        from stock_runtime import StockRuntime
        from reference_combine_hook import install_reference_combine
        r = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        replacement = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        stats = install_reference_combine(replacement)
        obj, aux, rows, outputs, bounds = (r.alloc(n) for n in (0xc00, 0xf00, 160, 16, 8))
        self.assertEqual(tuple(replacement.alloc(n) for n in (0xc00, 0xf00, 160, 16, 8)),
                         (obj, aux, rows, outputs, bounds))
        r.write(obj + 0x240, '<I', 1)
        r.write(obj + 0x248, '<Q', bounds)
        r.write(obj + 0x254, '<I', 0)
        rng = random.Random(66_988)
        for i in range(8000):
            model, method = rng.choice((0, 1, 2, 3, 4, 5, 0xffffffff)), rng.randrange(10)
            flags = tuple(rng.choice((0, 1, 255)) for _ in range(3))
            previous, candidate, coarse, centres = [tuple(rng.uniform(-1000, 1000) for _ in range(2)) for _ in range(4)]
            if i % 13 == 0:
                previous = (-0., 0.)
            border = rng.choice((0, 1, 2, 3, 4, 254, 255))
            region = tuple(rng.randrange(256) for _ in range(4))
            antennas = tuple(rng.choice((region[a*2], region[a*2+1], rng.randrange(256))) for a in (0, 1))
            r.write(bounds + 4, '<4B', *region)
            r.write(obj + 0xb6e, '<3B', *flags)
            r.write(aux + 0xe54, '<2B', *antennas)
            r.write(aux + 0xe60, '<2B', 4, 4)
            r.write(aux + 0xe6c, '<I', border)
            r.write(aux + 0xdf0, '<2d', *coarse)
            r.write(aux + 0xe10, '<2d', *centres)
            r.write(outputs, '<2d', *previous)
            all_rows = [rng.uniform(-10, 10) for _ in range(20)]
            all_rows[method*2:method*2+2] = candidate
            r.write(rows, '<20d', *all_rows)
            near = [antenna_near_border(a, antennas[a], 1, [region], 0, (), flags[:2], flags[2]) for a in (0, 1)]
            expected_out, expected_row = combine_position(model, previous, candidate, coarse, centres,
                                                           border, flags[:2], flags[2], near)
            for pointer, length in ((obj, 0xc00), (aux, 0xf00), (rows, 160), (outputs, 16), (bounds, 8)):
                replacement.uc.mem_write(pointer, bytes(r.uc.mem_read(pointer, length)))
            r.call(0x66fa8c, obj, outputs, outputs+8, rows, aux, model, method)
            replacement.call(0x66fa8c, obj, outputs, outputs+8, rows, aux, model, method)
            self.assertEqual(bytes(r.uc.mem_read(outputs, 16)), struct.pack('<2d', *expected_out), (i, model))
            all_rows[method*2:method*2+2] = expected_row
            self.assertEqual(bytes(r.uc.mem_read(rows, 160)), struct.pack('<20d', *all_rows), (i, model))
            for pointer, length in ((obj, 0xc00), (aux, 0xf00), (rows, 160), (outputs, 16)):
                self.assertEqual(bytes(r.uc.mem_read(pointer, length)), bytes(replacement.uc.mem_read(pointer, length)), (i, model))
        self.assertEqual(stats['calls'], 8000)
        self.assertGreater(stats['border_calls'], 0)

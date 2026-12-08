import os
import random
import unittest

from pen_power_assembly import assemble_windows, peak_matches


class PowerAssemblyTests(unittest.TestCase):
    def test_peak_ties_and_wrap(self):
        self.assertTrue(peak_matches([0]*9, -4, 252))
        self.assertFalse(peak_matches([0]*9, -4, 0))
        self.assertTrue(peak_matches([1, 2, 2, 0, 0, 0, 0, 0, 0], 255, 0))
        with self.assertRaises(ValueError):
            peak_matches([0]*8, 0, 0)
        with self.assertRaises(ValueError):
            assemble_windows([], ((0, 20),)*2, ((1., 1.),)*2, (21, 21))

    def test_only_tip_controls_boundary_and_consistency(self):
        tip = ([0, 0, 0, 0, 10, 0, 0, 0, 0], [0]*9, 10)
        ring = ([0]*9, [0]*9, 0)
        _, consistent, boundary = assemble_windows(
            ((tip, tip), (ring, ring)), ((0, 20),)*2, ((1., 1.),)*2, (21, 21))
        self.assertTrue(consistent)
        self.assertFalse(boundary)
        _, consistent, boundary = assemble_windows(
            ((ring, tip),), ((0, 20),)*2, ((1., 1.),)*2, (21, 21))
        self.assertFalse(consistent)
        self.assertTrue(boundary)

    @unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
    def test_stock_and_replacement(self):
        from stock_runtime import StockRuntime
        from reference_power_assembly_hook import install_reference_power_assembly
        stock = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        reference = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        install_reference_power_assembly(reference)
        blocks = []
        for r in (stock, reference):
            blocks.append([r.alloc(n) for n in (0x1700, 0x200, 0x1300, 0x600, 0x200)])
            r.write(r.read(0xc2e3a8, '<Q')[0], '<Q', blocks[-1][-1])
            r.write(r.read(0xc2df98, '<Q')[0], '<I', 0)
        rng = random.Random(0x683168)
        for case in range(1000):
            hover, ring = case % 3, case % 2
            counts = (rng.randrange(20, 100), rng.randrange(20, 100))
            windows = []
            for transmitter in range(2):
                pair = []
                for axis in range(2):
                    center = rng.choice((0, counts[axis]-1, rng.randrange(counts[axis])))
                    real = [rng.randrange(-32768, 32768) for _ in range(9)]
                    imag = [rng.randrange(-32768, 32768) for _ in range(9)]
                    if case % 13 == 0:
                        real = imag = [0]*9
                    pair.append((real, imag, center))
                windows.append(pair)
            coefficients = tuple((rng.random()*2, rng.random()*2) for _ in range(2))
            for r, (obj, out, inp, dfts, config) in zip((stock, reference), blocks):
                r.uc.mem_write(obj, bytes([0x5a])*0x1700)
                r.uc.mem_write(out, bytes([0xa5])*0x200)
                r.write(obj+0x1694, '<2H', *counts)
                for axis in range(2):
                    r.write(config+0x140+hover*16+axis*8, '<2f', *coefficients[axis])
                    r.write(inp+7+axis*2, '<2B', 0, counts[axis]-1)
                for transmitter, pair in enumerate(windows):
                    for axis, (real, imag, center) in enumerate(pair):
                        # Noncontiguous selectors catch hard-coded tip/ring offsets.
                        selector = 3+transmitter*5+axis
                        r.write(inp+0x12e4+transmitter*2+axis, '<B', selector)
                        dft = dfts+(0x300 if axis == 0 else 0)+selector*0x30
                        r.write(dft+8, '<9h', *real)
                        r.write(dft+0x1a, '<9h', *imag)
                        r.write(dft+0x2c, '<bbB', center-4, center+4, center)
            results = [r.call(0x683168, *ptrs[:4], hover, ring)
                       for r, ptrs in zip((stock, reference), blocks)]
            self.assertEqual(results[0], results[1], case)
            for index, size in ((0, 0x1700), (1, 0x200), (2, 0x1300), (3, 0x600)):
                self.assertEqual(bytes(stock.uc.mem_read(blocks[0][index], size)),
                                 bytes(reference.uc.mem_read(blocks[1][index], size)), (case, index))

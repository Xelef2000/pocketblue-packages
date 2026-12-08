import os
import random
import unittest

from pen_dft_peak import find_peak


class DftPeakTests(unittest.TestCase):
    def test_ties_empty_and_extreme(self):
        self.assertEqual(find_peak([3, -3], [4, -4], 0, 2), (0, 25))
        self.assertEqual(find_peak([0]*9, [0]*9, 3, 9), (3, 0))
        self.assertEqual(find_peak([], [], 200, 3), (200, 0))
        self.assertEqual(find_peak([-32768], [-32768], 0, 1), (0, 0x80000000))
        with self.assertRaises(ValueError):
            find_peak([0], [0], 0, 2)

    @unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
    def test_stock_and_replacement(self):
        from stock_runtime import StockRuntime
        from reference_dft_peak_hook import install_reference_dft_peak
        stock = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        replacement = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        stats = install_reference_dft_peak(replacement)
        pointers = [r.alloc(128) for r in (stock, replacement)]
        self.assertEqual(*pointers)
        ptr = pointers[0]
        rng = random.Random(0x6870d4)
        for case in range(2000):
            real = [rng.randrange(-32768, 32768) for _ in range(9)]
            imag = [rng.randrange(-32768, 32768) for _ in range(9)]
            start, end = rng.randrange(10), rng.randrange(10)
            if case % 7 == 0:
                real = imag = [rng.choice((0, -32768, 32767))]*9
            expected = find_peak(real, imag, start, end)
            for r in (stock, replacement):
                r.uc.mem_write(ptr, bytes([0x5a])*128)
                r.write(ptr+8, '<9h', *real)
                r.write(ptr+0x1a, '<9h', *imag)
                r.call(0x6870d4, ptr+64, ptr+68, ptr, start, end)
                self.assertEqual((r.read(ptr+64, '<B')[0], r.read(ptr+68, '<I')[0]), expected)
            self.assertEqual(bytes(stock.uc.mem_read(ptr, 128)),
                             bytes(replacement.uc.mem_read(ptr, 128)), case)
        self.assertEqual(stats['calls'], 2000)

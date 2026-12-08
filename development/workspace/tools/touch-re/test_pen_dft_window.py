import os
import random
import unittest

from pen_dft_window import power_window


class DftWindowTests(unittest.TestCase):
    def test_interior_and_guards(self):
        self.assertEqual(power_window([3]*9, [4]*9, 10, (0, 20), (1., 1.)),
                         ((25,)*9, (25,)*9))
        with self.assertRaises(ValueError):
            power_window([0]*9, [0]*9, 255, (0, 20), (1., 1.))
        with self.assertRaises(ValueError):
            power_window([0]*9, [0]*9, 123, (0, 123), (1., 1.))

    @unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
    def test_stock_valid_windows(self):
        self.check_valid_windows(False)

    @unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
    def test_replacement_valid_windows(self):
        self.check_valid_windows(True)

    def check_valid_windows(self, replacement):
        from stock_runtime import StockRuntime
        r = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        if replacement:
            from reference_dft_window_hook import install_reference_dft_window
            install_reference_dft_window(r)
        dft, cooked, raw, roi_ptr, config = [r.alloc(n) for n in (48, 64, 64, 4, 0x200)]
        r.write(r.read(0xc2e3a8, '<Q')[0], '<Q', config)
        r.write(r.read(0xc2df98, '<Q')[0], '<I', 0)
        rng = random.Random(0x686374)
        for case in range(2000):
            axis, hover = case % 2, case % 3
            low = rng.randrange(5)
            high = low + rng.randrange(9) if case % 4 == 0 else rng.randrange(20, 100)
            center = min(high, max(low, rng.choice(
                (low, low+1, low+3, (low+high)//2, high-3, high-1, high))))
            real = [rng.randrange(-32768, 32768) for _ in range(9)]
            imag = [rng.randrange(-32768, 32768) for _ in range(9)]
            coefficients = (rng.uniform(0, 2), rng.uniform(0, 2))
            if case % 17 == 0:
                low = high = center = 0
                real = imag = [-32768]*9
                coefficients = (2., 2.)
            elif case % 19 == 0:
                low, high, center = 0, 122, 122
            r.write(config+0x140+hover*16+axis*8, '<2f', *coefficients)
            coefficients = r.read(config+0x140+hover*16+axis*8, '<2f')
            r.write(roi_ptr+axis*2, '<2B', low, high)
            r.write(dft+8, '<9h', *real)
            r.write(dft+0x1a, '<9h', *imag)
            r.write(dft+0x2c, '<bbB', center-4, center+4, center)
            r.uc.mem_write(cooked, bytes([0x5a])*64)
            r.uc.mem_write(raw, bytes([0x5a])*64)
            expected = power_window(real, imag, center, (low, high), coefficients)
            r.call(0x686374, dft, cooked, raw, axis, hover, roi_ptr)
            self.assertEqual((r.read(cooked, '<9I'), r.read(raw, '<9I')), expected, case)
            self.assertEqual(bytes(r.uc.mem_read(cooked+36, 28)), bytes([0x5a])*28)
            self.assertEqual(bytes(r.uc.mem_read(raw+36, 28)), bytes([0x5a])*28)

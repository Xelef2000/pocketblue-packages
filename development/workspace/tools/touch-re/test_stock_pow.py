import os
import struct
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBM'), 'private Android libm not supplied')
class StockPowTests(unittest.TestCase):
    def test_exact_cases_and_bounds(self):
        from stock_pow import StockPow
        oracle = StockPow(os.environ['DUO2_STOCK_LIBM'])
        bits = lambda x: struct.unpack('<Q', struct.pack('<d', x))[0]
        for x, y, value in ((2., 3., 8.), (9., .5, 3.), (0., 1., 0.),
                            (0., 0., 1.), (4., -1., .25), (1., 3.7, 1.)):
            self.assertEqual(oracle.evaluate_power(bits(x), bits(y))[0], bits(value))
        for x, y in ((-1., .5), (0., -1.), (1., 17.), (float('nan'), 1.)):
            with self.assertRaises(ValueError):
                oracle.evaluate_power(bits(x), bits(y))

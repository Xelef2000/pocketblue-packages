import math
import os
import random
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBM'), 'private Android libm not supplied')
class StockTrigTests(unittest.TestCase):
    def test_exact_and_random_cases(self):
        from stock_trig import StockTrig, bits, value
        s = StockTrig(os.environ['DUO2_STOCK_LIBM'])
        for name, args, expected in (
            ('asin', (0.,), (0.,)), ('acos', (1.,), (0.,)),
            ('atan', (-0.,), (-0.,)), ('tan', (-0.,), (-0.,)),
            ('sincos', (-0.,), (-0., 1.)), ('atan2', (0., 1.), (0.,)),
            ('atan2', (-0., -1.), (-math.pi,))):
            self.assertEqual(s.evaluate_trig(name, [bits(x) for x in args])[0],
                             tuple(bits(x) for x in expected))
        rng = random.Random(8733)
        for name in s.ENTRIES:
            for _ in range(100):
                limit = 1. if name in ('asin', 'acos') else 100.
                args = [rng.uniform(-limit, limit) for _ in range(2 if name == 'atan2' else 1)]
                out, _ = s.evaluate_trig(name, [bits(x) for x in args])
                expected = (math.sin(args[0]), math.cos(args[0])) if name == 'sincos' else (getattr(math, name)(*args),)
                for actual, target in zip(out, expected):
                    self.assertAlmostEqual(value(actual), target, delta=max(1e-14, abs(target)*1e-14))

    def test_domain_guards(self):
        from stock_trig import StockTrig, bits
        s = StockTrig(os.environ['DUO2_STOCK_LIBM'])
        for name, args in [('asin', [2.]), ('acos', [-2.]), ('atan', [float('nan')]),
                           ('sincos', [1e6]), ('atan2', [1.])]:
            with self.assertRaises(ValueError):
                s.evaluate_trig(name, [bits(x) for x in args])

import os
import random
import unittest
from pen_tip_normalizer import tip_normalizer


class TipNormalizerTests(unittest.TestCase):
    def test_history_lags_one_sample(self):
        first = tip_normalizer([1.]*10, (2, 2), (-1., -1.), 0, 2)
        self.assertEqual(first, (.1, (.1, -1.), 1, (2, 2)))
        second = tip_normalizer([2.]*10, (2, 2), first[1], first[2], 2)
        self.assertEqual(second, (.05, (.05, .1), 1, (2, 2)))
        self.assertEqual(tip_normalizer([3.]*10, (4, 4), second[1], second[2], 0),
                         (.1, (.05, .1), 1, (4, 4)))

    def test_zero_and_reset(self):
        self.assertEqual(tip_normalizer([0.]*10, (0, 1), (2., 3.), 255, 0),
                         (float('inf'), (2., 3.), 0, (0, 1)))


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private stock library not supplied')
class StockTipNormalizerTests(unittest.TestCase):
    def test_stateful_differential(self):
        from stock_runtime import StockRuntime
        from reference_tip_normalizer_hook import install_reference_tip_normalizer
        stock = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        replacement = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        stats = install_reference_tip_normalizer(replacement)
        aux, inp = stock.alloc(0xf00), stock.alloc(0x300)
        self.assertEqual((replacement.alloc(0xf00), replacement.alloc(0x300)), (aux, inp))
        rng = random.Random(671644)
        data = rng.randbytes(0xf00)
        for runtime in (stock, replacement):
            runtime.uc.mem_write(aux, data)
            for identity in range(3):
                runtime.write(aux+0x940+identity*16, '<2d', -1., -1.)
                runtime.write(aux+0xdb0+identity, '<B', 0)
        for case in range(8000):
            identity = rng.randrange(3)
            phase = rng.choice((0, 1, 2, 3, 255))
            methods = tuple(rng.choice((0, 1, 2, 4, 5, 0xffffffff)) for _ in range(2))
            if case % 5 == 0:
                methods = (4, 4)
            amplitudes = [rng.uniform(0, 1e10) for _ in range(10)] if case % 11 else [0.]*10
            for runtime in (stock, replacement):
                runtime.write(inp+0x2b0, '<B', identity)
                runtime.write(inp+0x2b8, '<B', phase)
                runtime.write(aux+0xe44, '<2I', *methods)
                runtime.write(aux+0x860, '<10d', *amplitudes)
                runtime.call(0x671644, 0, aux, inp)
            self.assertEqual(bytes(stock.uc.mem_read(aux, 0xf00)),
                             bytes(replacement.uc.mem_read(aux, 0xf00)), case)
        self.assertEqual(stats['calls'], 8000)
        self.assertGreater(stats['reuse_history'], 0)

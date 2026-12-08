import os
import random
import struct
import unittest
from touch_likelihood import quadratic_score


class LikelihoodTests(unittest.TestCase):
    def test_identity_and_masks(self):
        rows = [[1.]+[0.]*(9-i) for i in range(10)]
        args = ([1.]*10, [0]*10, [0.]*10, rows, 0., 2., 1., 3, 4)
        self.assertEqual(quadratic_score(*args), -2.)
        self.assertEqual(quadratic_score(args[0], [1]*10, *args[2:]), 3.)
        self.assertEqual(quadratic_score(*args[:-2], 5, 4), -9999.)


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
class LikelihoodOracleTests(unittest.TestCase):
    def test_random_models(self):
        from stock_runtime import StockRuntime
        from reference_touch_likelihood_hook import calculate
        r = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        obj, blob, cfg = r.alloc(0x19640), r.alloc(0xb0), r.alloc(0x900)
        features, masks = r.alloc(40), r.alloc(10)
        r.write(obj+0x16608, '<Q', cfg)
        rng = random.Random(2026110602)
        for i in range(2000):
            r.write(cfg, '<576f', *(rng.uniform(-3., 3.) for _ in range(576)))
            r.write(cfg+0x870, '<4I', *(rng.randrange(10) for _ in range(4)))
            r.write(obj+0x16580, '<B', i % 3)
            r.write(obj+0x19634, '<f', rng.uniform(-4., 4.))
            r.uc.mem_write(blob, rng.randbytes(0xb0))
            r.write(blob+0x38, '<H', i % 10)
            r.write(features, '<10f', *(rng.uniform(-5., 5.) for _ in range(10)))
            r.write(masks, '<10B', *(rng.choice((0, 0, 0, 1, 2)) for _ in range(10)))
            expected = bytearray(r.uc.mem_read(blob, 0xb0))
            scores = calculate(r, obj, blob, features, masks)
            struct.pack_into('<4f', expected, 0xa0, *scores)
            r.call(0x5dc604, obj, blob, features, masks)
            self.assertEqual(bytes(r.uc.mem_read(blob, 0xb0)), bytes(expected), i)

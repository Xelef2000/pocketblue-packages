import math
import os
import random
import struct
import unittest
from pen_model_features import model_features


class ModelFeaturesTests(unittest.TestCase):
    def test_symmetric(self):
        values = model_features([1.]*5, [1.]*9, 0, 1., 0., 0, 3, 4, 2.)
        self.assertEqual(values[2], 0.)
        self.assertEqual(values[9], 0.)
        self.assertNotIn(1, values)

    def test_guard(self):
        with self.assertRaises(ValueError):
            model_features([1.]*5, [1.]*9, 3, 1., 0., 0, 3, 4, 2.)


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
class StockModelFeaturesTests(unittest.TestCase):
    def test_differential(self):
        from stock_runtime import StockRuntime
        from reference_model_features_hook import install_reference_model_features
        stock = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        replacement = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        stats = install_reference_model_features(replacement)
        aux, out, extra = (stock.alloc(n) for n in (0xf00, 128, 16))
        self.assertEqual(tuple(replacement.alloc(n) for n in (0xf00, 128, 16)), (aux, out, extra))

        def sincos(sine, cosine, *unused):
            from unicorn import arm64_const as arm
            angle = struct.unpack('<d', struct.pack('<Q', stock.uc.reg_read(arm.UC_ARM64_REG_D0)))[0]
            stock.write(sine, '<d', math.sin(angle))
            stock.write(cosine, '<d', math.cos(angle))
        stock.callbacks['sincos'] = sincos
        rng = random.Random(0x672a00)
        for case in range(6000):
            axis = case % 2
            destination = out + 8 if case % 2 else aux + 0xb00
            stock.write(aux, '<480d', *[rng.uniform(0,1000) for _ in range(480)])
            tip, ring = ([rng.uniform(0, 1000) for _ in range(n)] for n in (5, 9))
            if case % 11 == 0:
                tip = [0.]*5
            if case % 13 == 0:
                ring = [float('nan')]*9
            stock.write(aux + 0x860 + axis * 40, '<5d', *tip)
            stock.write(aux + 0x8b0 + axis * 72, '<9d', *ring)
            stock.write(aux + 0xdf0 + axis * 8, '<d', rng.uniform(-100, 100))
            stock.write(aux + 0xe00 + axis * 8, '<d', rng.uniform(-100, 100))
            for offset in (0xe54, 0xe64):
                stock.write(aux + offset + axis, '<b', rng.randrange(-128, 128))
            stock.write(aux + 0xe62 + axis, '<b', rng.randrange(-8, 9))
            stock.write(aux + 0xe60 + axis, '<B', rng.randrange(256))
            stock.write(extra, '<2d', 12., 13.)
            stock.uc.mem_write(out, bytes([0x5a])*128)
            for pointer, size in ((aux, 0xf00), (out, 128), (extra, 16)):
                replacement.uc.mem_write(pointer, bytes(stock.uc.mem_read(pointer, size)))
            stock.call(0x672a00, 0, aux, destination, extra, axis)
            replacement.call(0x672a00, 0, aux, destination, extra, axis)
            for pointer, size in ((aux, 0xf00), (out, 128), (extra, 16)):
                self.assertEqual(bytes(stock.uc.mem_read(pointer, size)),
                                 bytes(replacement.uc.mem_read(pointer, size)), case)
        self.assertEqual(stats['calls'], 6000)

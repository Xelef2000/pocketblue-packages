import os
import random
import unittest

from pen_voltage_normalization import normalize


class VoltageNormalizationTests(unittest.TestCase):
    def test_shape_and_range(self):
        powers = [[4] * 9, [16] * 9]
        self.assertEqual(normalize(.5, 1., powers, powers),
                         ([[1.] * 9, [4.] * 9], [[1.] * 9, [4.] * 9]))
        with self.assertRaises(ValueError):
            normalize(1., 0., powers, powers)
        with self.assertRaises(ValueError):
            normalize(1., 1., [[-1] * 9] * 2, powers)

    @unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private stock oracle not supplied')
    def test_stock_leaf(self):
        from stock_runtime import StockRuntime
        r = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        obj, inp, config, aux = r.alloc(0x20), r.alloc(0x400), r.alloc(0x130), r.alloc(0x900)
        tip_out, ring_out = r.alloc(144), r.alloc(144)
        r.write(obj + 0x10, '<Q', config)
        rng = random.Random(6828)
        for _ in range(1000):
            voltage, reference = rng.uniform(.1, 3), rng.uniform(.1, 3)
            tip = [rng.randrange(2**32) for _ in range(18)]
            ring = [rng.randrange(2**32) for _ in range(18)]
            r.write(inp + 0x3f4, '<f', voltage)
            r.write(config + 0x128, '<f', reference)
            r.write(aux + 0x7d0, '<18I', *tip)
            r.write(aux + 0x818, '<18I', *ring)
            r.call(0x680828, obj, inp, aux, tip_out, ring_out)
            expected = normalize(voltage, reference, (tip[:9], tip[9:]), (ring[:9], ring[9:]))
            for out, axes in zip((tip_out, ring_out), expected):
                self.assertEqual(r.read(out, '<18d'), tuple(axes[0] + axes[1]))

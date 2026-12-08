import os
import random
import unittest

from pen_voltage_average import VoltageAverage, f32


class VoltageAverageTests(unittest.TestCase):
    def test_publication_and_gates(self):
        state = VoltageAverage(10., 298, .9, .7)
        self.assertIsNone(state.update(.8, valid=False))
        self.assertEqual(state.count, 298)
        self.assertIsNone(state.update(.8))
        self.assertEqual(state.count, 299)
        self.assertEqual(state.update(.8), state.last_average)

    @unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private stock oracle not supplied')
    def test_stock_scalar_stage(self):
        from stock_runtime import StockRuntime
        r = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        obj, inp, history = r.alloc(0x300), r.alloc(0x30), r.alloc(0x200)
        r.write(obj + 8, '<Q', history)
        r.write(history + 0x2c + 0x1b, '<B', 0)
        rng = random.Random(761)
        for _ in range(1000):
            total, alpha, sample = map(f32, (rng.uniform(0, 1000), rng.uniform(.8, .9999), rng.uniform(.1, 2)))
            count = rng.choice((0, 298, 299, 300, 1000))
            state = VoltageAverage(total, count, alpha, f32(.7))
            r.write(obj + 0x64, '<fIf', total, count, alpha)
            r.write(obj + 0x74, '<f', state.last_average)
            r.write(inp + 8, '<B', 1)
            r.write(inp + 12, '<f', sample)
            r.call(0x64bc6c, obj, inp, 1)
            state.update(sample)
            self.assertEqual(r.read(obj + 0x64, '<fI'), (state.accumulator, state.count))
            self.assertEqual(r.read(obj + 0x74, '<f')[0], state.last_average)

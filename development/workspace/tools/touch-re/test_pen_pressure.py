"""Synthetic pressure sequences, optionally checked against stock ARM64."""
import os
import random
import unittest
from pen_pressure import PressureSmoother


class PressureTests(unittest.TestCase):
    def test_hold_reset_and_full_scale(self):
        smoother = PressureSmoother(.5, 10)
        self.assertEqual(smoother.update(100, 2), 100)
        self.assertEqual(smoother.update(109, 2), 100)
        self.assertEqual(smoother.update(110, 2), 105)
        self.assertEqual(smoother.update(500, 1), 0)
        self.assertEqual(smoother.update(4090, 2), 4090)
        self.assertEqual(smoother.update(4096, 2), 4096)

    def test_invalid_configuration_rejected(self):
        for alpha, threshold in ((float('nan'), 1), (1.1, 1), (.5, -1)):
            with self.assertRaises(ValueError):
                PressureSmoother(alpha, threshold)


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private stock library not supplied')
class StockPressureTests(unittest.TestCase):
    def test_sequence_parity(self):
        from stock_runtime import StockRuntime
        r = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        smoother, config, report = (r.alloc(n) for n in (0x400, 0x300, 0xc0))
        r.write(smoother, '<Q', config)
        rng = random.Random(142)
        for alpha in (0, .01, .1, .5, .9, 1):
            for threshold in (0, 1, 10, 4096, 65535):
                reference = PressureSmoother(alpha, threshold)
                r.write(config + 0x2d0, '<f', alpha)
                r.write(config + 0x2dc, '<H', threshold)
                r.write(smoother + 0x20, '<H', 0)
                samples = [0, 1, 4095, 4096, 65535] + [rng.randrange(65536) for _ in range(300)]
                for i, pressure in enumerate(samples):
                    state = 1 if i % 37 == 36 else 2
                    r.write(report + 0x88, '<H', pressure)
                    r.write(report + 0xa8, '<I', state)
                    r.call(0x64a8cc, smoother, report)
                    expected = reference.update(pressure, state)
                    self.assertEqual(r.read(report + 0x88, '<H')[0], expected,
                                     (alpha, threshold, i, pressure))
                    self.assertEqual(r.read(smoother + 0x20, '<H')[0], expected)


if __name__ == '__main__':
    unittest.main()

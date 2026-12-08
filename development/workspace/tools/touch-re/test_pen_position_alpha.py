"""Independent adaptive-weight reference checked against the stock leaf stage."""
import os
import random
import struct
import unittest
from pen_position_alpha import AlphaConfig, PositionAlpha


class AlphaTests(unittest.TestCase):
    def test_guard_requires_both_axes_and_five_samples(self):
        stage = PositionAlpha()
        for _ in range(8):
            stage.update((0, 0), (1000, 0), 2, 10, 0)
        self.assertFalse(stage.guard_active)
        for _ in range(4):
            stage.update((0, 0), (1000, 1000), 2, 10, 0)
        self.assertFalse(stage.guard_active)
        self.assertAlmostEqual(stage.update((0, 0), (1000, 1000), 2, 10, 0)[0], .1)
        self.assertEqual(stage.counter, 20)
        for _ in range(20):
            stage.update((0, 0), (0, 0), 2, 10, 0)
        self.assertTrue(stage.guard_active)
        stage.update((0, 0), (0, 0), 2, 10, 0)
        self.assertFalse(stage.guard_active)

    def test_override_priority(self):
        stage = PositionAlpha(AlphaConfig(state1_override=.25, final_override=.75))
        self.assertEqual(stage.update((0, 0), (0, 0), 1, 10, .1, flag_b4=True), (.25, 0))
        self.assertEqual(stage.update((0, 0), (0, 0), 1, 10, .1, flag_b4=True, flag_b5=True), (.75, 0))

    def test_invalid_input(self):
        with self.assertRaises(ValueError):
            PositionAlpha().update((0, 0), (0, 0), 2, 0, 0)
        with self.assertRaises(ValueError):
            AlphaConfig(final_override=float('nan'))


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private stock library not supplied')
class StockAlphaTests(unittest.TestCase):
    def test_differential_sequences(self):
        from stock_runtime import StockRuntime
        from unicorn import arm64_const as arm
        r = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        smoother, config, report, bias_pointer = (r.alloc(n) for n in (0x400, 0x300, 0xc0, 4))
        r.write(smoother, '<Q', config)
        rng = random.Random(3101)
        for enabled in (False, True):
            stage = PositionAlpha(AlphaConfig(enabled, .25, .75))
            r.write(smoother + 0xa0, '<H', 0)
            r.write(config + 0x130, '<B', enabled)
            r.write(config + 0x170, '<f', .25)
            r.write(config + 0x128, '<f', .75)
            for i in range(3000):
                previous = (rng.randrange(-20000, 20000), rng.randrange(-20000, 20000))
                # Force guard entry/exit, threshold edges, overrides and ordinary motion.
                delta = ((1000, 1000) if i % 100 < 10 else
                         (600, 600) if i % 100 < 40 else
                         (rng.randrange(-1200, 1200), rng.randrange(-1200, 1200)))
                current = tuple(a + b for a, b in zip(previous, delta))
                state = 2 if i % 100 < 60 else rng.randrange(6)
                denominator = rng.choice((.1, 10, 500, 10000, 1000000))
                bias = rng.choice((0, .01, .1, .5))
                b4, b5 = i % 43 == 0, i % 47 == 0
                r.write(smoother + 0x18, '<ii', *previous)
                r.write(smoother + 0xa4, '<I', state)
                r.write(report, '<ii', *current)
                r.write(report + 0xb4, '<BB', b4, b5)
                r.write(bias_pointer, '<f', bias)
                r.uc.reg_write(arm.UC_ARM64_REG_S0, struct.unpack('<I', struct.pack('<f', denominator))[0])
                r.call(0x64b02c, smoother, report, bias_pointer)
                actual = r.uc.reg_read(arm.UC_ARM64_REG_S0)
                weight, new_bias = stage.update(previous, current, state, denominator, bias,
                                                flag_b4=b4, flag_b5=b5)
                self.assertEqual(actual, struct.unpack('<I', struct.pack('<f', weight))[0], (enabled, i))
                self.assertEqual(r.read(bias_pointer, '<f')[0], new_bias)
                self.assertEqual(r.read(smoother + 0xa0, '<BB'), (stage.counter, stage.guard_active))
                self.assertEqual(r.read(smoother + 0x98, '<ff'), stage.delta)


if __name__ == '__main__':
    unittest.main()

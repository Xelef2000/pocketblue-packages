import os
import random
import struct
import unittest
from pen_position_alpha import AlphaConfig
from pen_position_iir import IIRConfig, PositionIIR


def config():
    return IIRConfig(
        AlphaConfig(True, 0.25, 0.75),
        ((0.01, 100), (0.05, 500), (0.1, 1000), (0.2, 2000)),
        0.15,
        0.3,
        0.2,
        4,
        0.1,
    )


class IIRTests(unittest.TestCase):
    def test_initial_and_transition_states(self):
        stage = PositionIIR(config())
        self.assertEqual(stage.update((0, 0), (100, 200), 0, 1), (100.0, 200.0))
        self.assertEqual(stage.update((0, 0), (100, 200), 1, 2), (100.0, 200.0))
        self.assertEqual(stage.update((0, 0), (100, 200), 2, 1), (50.0, 100.0))

    def test_invalid_inputs(self):
        with self.assertRaises(ValueError):
            PositionIIR(config()).update((0, 0), (0, 0), 7, 1)
        with self.assertRaises(ValueError):
            PositionIIR(config()).update(
                (0, 0), (0, 0), 1, 1, edge_override=float("nan")
            )


@unittest.skipUnless(
    os.environ.get("DUO2_STOCK_LIBRARY"), "private stock library not supplied"
)
class StockIIRTests(unittest.TestCase):
    def test_differential_sequences(self):
        from stock_runtime import StockRuntime
        from unicorn import arm64_const as arm

        r = StockRuntime(os.environ["DUO2_STOCK_LIBRARY"])
        smoother, cfg, speed, report, output = (
            r.alloc(n) for n in (0x400, 0x400, 0x100, 0x100, 16)
        )
        r.write(smoother, "<Q", cfg)
        r.write(smoother + 0x10, "<Q", speed)
        c = config()
        r.write(cfg + 0x130, "<B", c.alpha.guard_enabled)
        r.write(cfg + 0x170, "<f", c.alpha.state1_override)
        r.write(cfg + 0x128, "<f", c.alpha.final_override)
        for i, (bias, denominator) in enumerate(c.categories):
            r.write(cfg + 0x298 + i * 12, "<ff", bias, denominator)
        r.write(cfg + 0x2BC, "<f", c.normal_bias)
        r.write(cfg + 0x2D4, "<ff", c.special_bias, c.transition_cap)
        r.write(cfg + 0x2E2, "<B", c.transition_samples)
        r.write(cfg + 0x2E4, "<f", c.edge_cap)
        overrides = r.symbol("_ZN28HastaPostProcessingSmoothing12mCliIirAlphaE")
        rng = random.Random(31012)
        stage = PositionIIR(c)
        for i in range(6000):
            previous = tuple(rng.randrange(-20000, 20000) for _ in range(2))
            current = tuple(v + rng.randrange(-1500, 1500) for v in previous)
            previous_state = rng.randrange(6)
            current_state = previous_state if i % 3 else rng.randrange(6)
            category, previous_mode = rng.randrange(4), rng.randrange(4)
            regions = (
                (rng.randrange(6), rng.randrange(6))
                if i % 10 == 0
                else stage.previous_regions
            )
            speeds = tuple(
                rng.choice((0.0, 99.0, 100.0, 101.0, 300.0)) for _ in range(2)
            )
            report_mode = rng.randrange(3)
            flags = (i % 13 == 0, i % 17 == 0, i % 23 == 0, i % 29 == 0)
            normal_override = 0.6 if i % 7 == 0 else None
            edge_override = 0.4 if i % 11 == 0 else None
            r.write(smoother + 0x18, "<ii", *previous)
            r.write(smoother + 0xA4, "<I", previous_state)
            r.write(smoother + 0xB4, "<I", previous_mode)
            r.write(speed + 0x50, "<ff", *speeds)
            r.write(report, "<ii", *current)
            r.write(report + 0x8C, "<ii", *regions)
            r.write(report + 0xA8, "<IB", current_state, category)
            r.write(report + 0xB4, "<BB", *flags[:2])
            r.write(report + 0xB9, "<BB", *flags[2:])
            r.write(report + 0xC0, "<I", report_mode)
            r.write(
                overrides,
                "<fB3xfB",
                edge_override or 0,
                edge_override is not None,
                normal_override or 0,
                normal_override is not None,
            )
            r.uc.reg_write(arm.UC_ARM64_REG_X8, output)
            r.call(0x64ADF0, smoother, report)
            expected = stage.update(
                previous,
                current,
                previous_state,
                current_state,
                category=category,
                previous_mode=previous_mode,
                regions=regions,
                speeds=speeds,
                report_mode=report_mode,
                flag_b4=flags[0],
                flag_b5=flags[1],
                flag_b9=flags[2],
                flag_ba=flags[3],
                normal_override=normal_override,
                edge_override=edge_override,
            )
            self.assertEqual(
                bytes(r.uc.mem_read(output, 16)), struct.pack("<dd", *expected), i
            )
            self.assertEqual(
                r.read(smoother + 0xA8, "<iiB"),
                (*stage.previous_regions, stage.transition_remaining),
                i,
            )
            self.assertEqual(
                r.read(smoother + 0xA0, "<BB"),
                (stage.alpha.counter, stage.alpha.guard_active),
                i,
            )
            self.assertEqual(r.read(smoother + 0x98, "<ff"), stage.alpha.delta, i)

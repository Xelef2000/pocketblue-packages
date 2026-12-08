import os
import random
import unittest
from pen_position_correction import OffsetCorrection, JitterRestrictor


class CorrectionTests(unittest.TestCase):
    def test_offset_hold_and_reset(self):
        s = OffsetCorrection(0.5)
        self.assertEqual(s.update((0, 0), (10, -10), 1, enabled=True), (10, -10))
        self.assertEqual(
            s.update((0, 0), (20, -20), 1, enabled=True, hold=True), (10, -10)
        )
        self.assertEqual(s.update((0, 0), (30, -30), 2, enabled=True), (30, -30))

    def test_jitter_requires_limit_plus_two(self):
        s = JitterRestrictor((10000,) * 4, 2)
        s.update((10, 10), 0, 1, 0, 0)
        for i in range(3):
            s.update((11 + i, 10), 1, 1, 0, 0)
            self.assertFalse(s.active)
        self.assertEqual(s.update((14, 10), 1, 1, 0, 4), ((13, 10), 3))
        self.assertTrue(s.active)


@unittest.skipUnless(
    os.environ.get("DUO2_STOCK_LIBRARY"), "private stock library not supplied"
)
class StockCorrectionTests(unittest.TestCase):
    def test_differential_sequences(self):
        from stock_runtime import StockRuntime

        r = StockRuntime(os.environ["DUO2_STOCK_LIBRARY"])
        smoother, cfg, report = (r.alloc(n) for n in (0x400, 0x400, 0x100))
        r.write(smoother, "<Q", cfg)
        r.write(cfg + 0x2CC, "<f", 0.3)
        thresholds = (25, 100, 1000, 2500)
        for i, v in enumerate(thresholds):
            r.write(cfg + 0x294 + i * 12, "<I", v)
        r.write(
            r.symbol(
                "_ZN28HastaPostProcessingSmoothing29mJitterRestrictorCounterLimitE"
            ),
            "<I",
            10,
        )
        offset, jitter = OffsetCorrection(0.3), JitterRestrictor(thresholds, 10)
        rng = random.Random(31016)
        for i in range(6000):
            xy = (rng.randrange(-20000, 20000), rng.randrange(-20000, 20000))
            off = tuple(rng.randrange(-1000, 1000) for _ in range(2))
            state, mode = rng.randrange(6), rng.randrange(3)
            enabled, hold, b8 = i % 19 != 0, i % 7 == 0, i % 11 == 0
            r.write(report, "<ii", *xy)
            r.write(report + 0x24, "<ii", *off)
            r.write(report + 0xA8, "<I", state)
            r.write(report + 0xB0, "<I", mode)
            r.write(report + 0xB6, "<BBB", enabled, hold, b8)
            r.call(0x64A600, smoother, report)
            expected = offset.update(
                xy, off, state, enabled=enabled, hold=hold, flag_b8=b8, field_b0=mode
            )
            self.assertEqual(r.read(report, "<ii"), expected, i)
            self.assertEqual(
                r.read(smoother + 0x24, "<ffB"), (*offset.offset, offset.valid), i
            )
            self.assertEqual(r.read(smoother + 0xB8, "<B")[0], offset.pending_reset, i)
            # Long nearly stationary runs ensure the latch actually activates.
            xy = tuple(v + rng.randrange(-2, 3) for v in jitter.anchor)
            before = rng.randrange(6) if i % 50 == 0 else 1
            after = rng.randrange(6) if i % 50 == 0 else 1
            category, countdown = rng.randrange(4), rng.randrange(10)
            r.write(report, "<ii", *xy)
            r.write(report + 0xA8, "<IB", after, category)
            r.write(smoother + 0xA4, "<I", before)
            r.write(smoother + 0xB0, "<B", countdown)
            r.call(0x64A090, smoother, report)
            expected, countdown = jitter.update(xy, before, after, category, countdown)
            self.assertEqual(r.read(report, "<ii"), expected, i)
            self.assertEqual(r.read(report + 0xBD, "<B")[0], jitter.active, i)
            self.assertEqual(
                r.read(smoother + 0x238, "<iiiiIB"),
                (*jitter.anchor, *jitter.candidate, jitter.count, jitter.active),
                i,
            )
            self.assertEqual(r.read(smoother + 0xB0, "<B")[0], countdown, i)

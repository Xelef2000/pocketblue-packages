import os
import random
import unittest


@unittest.skipUnless(
    os.environ.get("DUO2_STOCK_LIBRARY"), "private oracle not supplied"
)
class TrackOracleTests(unittest.TestCase):
    def test_complete_memory_and_return(self):
        from stock_runtime import StockRuntime
        from reference_pen_track_hook import run_track
        from pen_track_manager import TrackManager

        r = StockRuntime(os.environ["DUO2_STOCK_LIBRARY"])
        obj, output, source, current, cfg, buffers, report = [
            r.alloc(n) for n in (0x48, 16, 0xB8, 0xC8, 0x30, 0xC90, 0xC8)
        ]
        regions = [
            (obj, 0x48),
            (output, 16),
            (source, 0xB8),
            (current, 0xC8),
            (cfg, 0x30),
            (buffers, 0xC90),
            (report, 0xC8),
        ]
        rng = random.Random(2026110919)
        for case in range(16000):
            for address, size in regions:
                r.uc.mem_write(address, rng.randbytes(size))
            r.write(obj, "<2Q", buffers, cfg)
            r.write(obj + 0x24, "<I", rng.randrange(6))
            r.write(obj + 0x2C, "<I", rng.choice([0, 1, 2, 255]))
            r.write(obj + 0x31, "<B", rng.randrange(2))
            r.write(
                obj + 0x34,
                "<2i2f",
                rng.randrange(-10000, 10000),
                rng.randrange(-10000, 10000),
                rng.uniform(-100, 100),
                rng.uniform(-100, 100),
            )
            r.write(obj + 0x10, "<2I", rng.randrange(8), rng.randrange(8))
            r.write(cfg + 0x20, "<5B", *(rng.randrange(8) for _ in range(5)))
            r.write(
                cfg + 0x28,
                "<2Hf",
                rng.randrange(30000),
                rng.randrange(30000),
                rng.uniform(0.1, 20),
            )
            r.write(
                source + 0x54, "<6i", *(rng.randrange(-10000, 10000) for _ in range(6))
            )
            r.write(source + 0x70, "<B", rng.choice([0, 1, 4, 5, 7, 8]))
            r.write(
                source + 0x74,
                "<3I",
                rng.randrange(6, 12),
                rng.randrange(4),
                rng.randrange(3),
            )
            r.write(source + 0x84, "<2I", rng.randrange(4), rng.randrange(3))
            r.write(source + 0xB4, "<I", rng.randrange(3))
            r.write(buffers + 0xC80, "<Q", report if case % 13 else 0)
            r.write(report + 0x18, "<Q", 0)
            before = [bytes(r.uc.mem_read(a, n)) for a, n in regions]
            if case % 17 == 0:
                state = TrackManager(before[0], before[4])
                state.reset()
                r.uc.mem_write(obj, bytes(state.data))
                expected_return = None
            else:
                expected_return = run_track(r, obj, output, source, current)
            expected = [bytes(r.uc.mem_read(a, n)) for a, n in regions]
            for (a, _), data in zip(regions, before):
                r.uc.mem_write(a, data)
            actual_return = r.call(
                0x620068 if case % 17 == 0 else 0x6201C8, obj, output, source, current
            )
            if expected_return is not None:
                self.assertEqual(actual_return & 0xFFFFFFFF, expected_return, case)
            for (a, n), data in zip(regions, expected):
                actual = bytes(r.uc.mem_read(a, n))
                if actual != data:
                    self.fail(
                        (
                            case,
                            hex(a),
                            [
                                (hex(i), x, y)
                                for i, (x, y) in enumerate(zip(actual, data))
                                if x != y
                            ][:30],
                        )
                    )

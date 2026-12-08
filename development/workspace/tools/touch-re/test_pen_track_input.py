import os
import random
import unittest


@unittest.skipUnless(
    os.environ.get("DUO2_STOCK_LIBRARY"), "private oracle not supplied"
)
class TrackInputOracleTests(unittest.TestCase):
    def test_complete_wrapper_state_and_reports(self):
        from stock_runtime import StockRuntime
        from reference_pen_track_input_hook import run_track_input

        r = StockRuntime(os.environ["DUO2_STOCK_LIBRARY"])
        sizes = (
            0x1708,
            0x280,
            8,
            0x90,
            8,
            0x90,
            0x30,
            0xC90,
            0xC8,
            0xC8,
            0x180,
            0x4D,
            16,
            0xB8,
        )
        addresses = [r.alloc(n) for n in sizes]
        (
            obj,
            cfg,
            scale,
            display,
            offsets,
            split,
            trackcfg,
            buffers,
            report,
            current,
            source,
            zero,
            output,
            scratch,
        ) = addresses
        regions = list(zip(addresses[:-1], sizes[:-1]))
        rng = random.Random(2026110930)
        for case in range(10000):
            for a, n in regions:
                r.uc.mem_write(a, bytes(n))
            r.write(obj, "<2Q", cfg, scale)
            r.write(obj + 0x20, "<Q", display)
            r.write(obj + 0x16E0, "<Q", offsets)
            r.write(obj + 0x1550, "<Q", split)
            r.write(obj + 0x1048, "<2Q", buffers, trackcfg)
            r.write(obj + 0x1048 + 0x24, "<I", rng.randrange(6))
            r.write(obj + 0x10, "<3i", 2000, 3000, rng.randrange(100))
            r.write(
                obj + 0x1658,
                "<3I",
                rng.randrange(6),
                rng.randrange(4),
                rng.randrange(3),
            )
            r.write(obj + 0x1674, "<I", rng.randrange(1000000))
            r.write(obj + 0x167D, "<B", rng.randrange(2))
            r.write(obj + 0x1680, "<2i", rng.randrange(2000), rng.randrange(3000))
            r.write(obj + 0x16A8, "<4i", 0, 2000, 0, 3000)
            r.write(
                obj + 0x16BC,
                "<2IH",
                rng.randrange(2),
                rng.choice([0, 100]),
                rng.randrange(20),
            )
            r.write(obj + 0x16C6, "<4B", *(rng.randrange(2) for _ in range(4)))
            r.write(obj + 0x16B8, "<B", rng.randrange(2))
            r.write(obj + 0x16E8, "<2B", rng.randrange(2), rng.randrange(2))
            r.write(obj + 0x12F0, "<2f", rng.uniform(-200, 200), rng.uniform(-200, 200))
            r.write(obj + 0x1548, "<H", rng.choice([0, 100]))
            r.write(obj + 0x154C, "<I", rng.randrange(2))
            r.write(split + 0x28, "<2i", 1000, 1500)
            r.write(cfg + 0x245, "<B", rng.randrange(2))
            r.write(cfg + 0x27E, "<H", 100)
            r.write(scale, "<B", rng.randrange(2))
            r.write(display + 0x20, "<2I", 2000, 3000)
            r.write(display + 0x38, "<2f", rng.uniform(0.5, 2), rng.uniform(0.5, 2))
            r.write(display + 0x48, "<4f", *(rng.uniform(-50, 50) for _ in range(4)))
            r.write(offsets, "<2f", rng.uniform(0, 1), rng.uniform(0, 1))
            r.write(trackcfg + 0x20, "<5B", *(rng.randrange(8) for _ in range(5)))
            r.write(trackcfg + 0x28, "<2Hf", 1000, 1000, 1.0)
            r.write(
                source + 0x20, "<20i", *(rng.randrange(-300, 3500) for _ in range(20))
            )
            r.write(
                source + 0x78, "<6i", *(rng.randrange(-300, 3500) for _ in range(6))
            )
            r.write(source + 0x70, "<f", rng.uniform(0.01, 30))
            r.write(source + 0xA0, "<2H", rng.randrange(9000), rng.randrange(36000))
            r.write(source + 0xA8, "<2I", rng.randrange(8), rng.randrange(8))
            r.write(source + 0xB0, "<B", rng.choice([0, 1, 4, 5, 7, 8]))
            r.write(source + 0xB4, "<I", rng.randrange(6, 12))
            r.write(source + 0xBC, "<B", rng.randrange(3))
            r.write(
                source + 0xC4,
                "<4I",
                rng.randrange(7),
                rng.randrange(7),
                rng.randrange(3),
                rng.randrange(4),
            )
            r.write(source + 0xD8, "<I", rng.randrange(3))
            for off in (
                0xE1,
                0xE2,
                0xE3,
                0xE4,
                0xE6,
                0xEE,
                0xF0,
                0xF1,
                0xF2,
                0xF3,
                0xF4,
                0x179,
            ):
                r.write(source + off, "<B", rng.randrange(2))
            r.write(source + 0x174, "<I", rng.randrange(3))
            r.write(zero, "<IH", rng.randrange(3), rng.randrange(4097))
            r.write(buffers + 0xC80, "<Q", report if case % 13 else 0)
            before = [bytes(r.uc.mem_read(a, n)) for a, n in regions]
            expected_return = run_track_input(
                r, obj, source, zero, output, current, scratch
            )
            expected = [bytes(r.uc.mem_read(a, n)) for a, n in regions]
            for (a, n), data in zip(regions, before):
                r.uc.mem_write(a, data)
            result = r.call(0x5F3420, obj, source, zero, output, current)
            self.assertEqual(result & 0xFFFFFFFF, expected_return & 0xFFFFFFFF, case)
            for region, ((a, n), data) in enumerate(zip(regions, expected)):
                actual = bytes(r.uc.mem_read(a, n))
                self.assertEqual(
                    actual,
                    data,
                    (
                        case,
                        region,
                        [
                            (hex(i), x, y)
                            for i, (x, y) in enumerate(zip(actual, data))
                            if x != y
                        ][:20],
                    ),
                )

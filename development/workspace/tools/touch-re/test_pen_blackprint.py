import os
import random
import unittest


@unittest.skipUnless(
    os.environ.get("DUO2_STOCK_LIBRARY"), "private oracle not supplied"
)
class BlackPrintOracleTests(unittest.TestCase):
    def test_complete_memory(self):
        from stock_runtime import StockRuntime
        from reference_pen_blackprint_hook import run_blackprint

        r = StockRuntime(os.environ["DUO2_STOCK_LIBRARY"])
        sizes = (0x20, 2, 0x2D0, 0x200, 8, 16, 2, 2, 4, 12, 512, 512, 0x600)
        addresses = [r.alloc(n) for n in sizes]
        (
            obj,
            out,
            source,
            cfg,
            thresholds,
            signals,
            peaks,
            second,
            roi,
            powers,
            signal0,
            signal1,
            dfts,
        ) = addresses
        regions = list(zip(addresses, sizes))
        rng = random.Random(2026110941)
        for case in range(24000):
            for a, n in regions:
                r.uc.mem_write(a, rng.randbytes(n))
            r.write(obj + 8, "<Q", cfg)
            r.write(
                obj + 0x10,
                "<2f2I",
                rng.random(),
                1 + rng.random(),
                rng.randrange(1000),
                rng.randrange(1000),
            )
            r.write(source, "<6Q", thresholds, signals, peaks, second, roi, powers)
            r.write(signals, "<2Q", signal0, signal1)
            r.write(source + 0x2C0, "<Q", dfts)
            r.write(source + 0x2C8, "<B", rng.randrange(16))
            r.write(
                source + 0x30,
                "<3B",
                rng.randrange(4),
                rng.randrange(2),
                rng.randrange(2),
            )
            r.write(source + 0x64, "<B", rng.randrange(3))
            r.write(cfg + 0xCC, "<2B", rng.randrange(10), rng.randrange(3))
            bounds = []
            tops = []
            for axis in range(2):
                start = rng.randrange(64)
                end = rng.randrange(start, 127)
                bounds.extend([start, end])
                tops.append(rng.choice([start, end, rng.randrange(128)]))
            r.write(roi, "<4B", *bounds)
            r.write(peaks, "<2B", *tops)
            for mode in range(4):
                r.write(
                    cfg + mode * 0x38 + 8, "<2f", rng.random() * 10, rng.random() * 10
                )
            before = [bytes(r.uc.mem_read(a, n)) for a, n in regions]
            run_blackprint(r, obj, out, source)
            expected = [bytes(r.uc.mem_read(a, n)) for a, n in regions]
            for (a, n), data in zip(regions, before):
                r.uc.mem_write(a, data)
            r.call(0x6623DC, obj, out, source)
            for index, ((a, n), data) in enumerate(zip(regions, expected)):
                actual = bytes(r.uc.mem_read(a, n))
                if actual != data:
                    import json
                    from pathlib import Path

                    Path("/results/pen-blackprint-failure-20261109-01.json").write_text(
                        json.dumps(
                            {
                                "case": case,
                                "addresses": addresses,
                                "before": [b.hex() for b in before],
                            }
                        )
                    )
                self.assertEqual(
                    actual,
                    data,
                    (
                        case,
                        index,
                        [
                            (hex(i), x, y)
                            for i, (x, y) in enumerate(zip(actual, data))
                            if x != y
                        ][:20],
                    ),
                )

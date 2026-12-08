import os
import random
import unittest


@unittest.skipUnless(
    os.environ.get("DUO2_STOCK_LIBRARY"), "private oracle not supplied"
)
class DigitalPostOracleTests(unittest.TestCase):
    def test_complete_memory(self):
        from stock_runtime import StockRuntime
        from reference_pen_digital_post_hook import run_digital_post

        r = StockRuntime(os.environ["DUO2_STOCK_LIBRARY"])
        obj, cfg, digital_cfg, source = [r.alloc(n) for n in (0x1708, 0x260, 8, 0x150)]
        regions = [(obj, 0x1708), (cfg, 0x260), (digital_cfg, 8), (source, 0x150)]
        rng = random.Random(2026110929)
        r.write(obj, "<Q", cfg)
        r.write(obj + 0x1648, "<Q", digital_cfg)
        r.write(digital_cfg, "<2H", 100, 400)
        for case in range(16000):
            r.uc.mem_write(source, rng.randbytes(0x150))
            r.write(
                cfg + 0x24C, "<2B", *(rng.choice([0, 4, 8, 128, 255]) for _ in range(2))
            )
            r.write(source + 0xB0, "<B", rng.choice([0, 1, 4, 4, 4]))
            r.write(source + 0xD0, "<i", rng.randrange(-1, 5))
            r.write(source + 0xDC, "<2B", rng.randrange(2), rng.randrange(2))
            r.write(source + 0xB8, "<I", rng.randrange(3))
            r.write(source + 0x1C, "<I", rng.choice([0, 0, 0, 123, 456]))
            r.write(source + 0x118, "<8B", *(rng.randrange(2) for _ in range(8)))
            r.write(source + 0x120, "<B", 8)
            r.write(source + 0x128, "<B", int(case % 11 != 0))
            r.write(source + 0xF8, "<8i", *(rng.randrange(-200, 201) for _ in range(8)))
            r.write(source + 0x18, "<I", case // 2)
            r.write(obj + 0x16D4, "<B", case % 2)
            r.write(obj + 0x1658, "<I", rng.randrange(4))
            before = [bytes(r.uc.mem_read(a, n)) for a, n in regions]
            run_digital_post(r, obj, source)
            expected = [bytes(r.uc.mem_read(a, n)) for a, n in regions]
            for (a, n), data in zip(regions, before):
                r.uc.mem_write(a, data)
            r.call(0x5F1230, obj, source)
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

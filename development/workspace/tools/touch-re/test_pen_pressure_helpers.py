import os
import random
import unittest


@unittest.skipUnless(
    os.environ.get("DUO2_STOCK_LIBRARY"), "private oracle not supplied"
)
class PressureHelpersOracleTests(unittest.TestCase):
    def test_memory(self):
        from stock_runtime import StockRuntime
        from reference_pen_pressure_helpers_hook import run_pressure_helper

        r = StockRuntime(os.environ["DUO2_STOCK_LIBRARY"])
        obj, source, process, digital, target, cfg, region0, region1 = [
            r.alloc(n) for n in (0x169A, 0x1348, 0x180, 0xC8, 0x460, 0x70, 256, 256)
        ]
        r.write(r.read(0xC2E258, "<Q")[0], "<2H", 64, 64)
        r.write(r.read(0xC2E970, "<Q")[0], "<2Q", region0, region1)
        regions = [
            (obj, 0x169A),
            (source, 0x1348),
            (process, 0x180),
            (digital, 0xC8),
            (target, 0x460),
            (cfg, 0x70),
            (region0, 256),
            (region1, 256),
        ]
        rng = random.Random(2026110940)
        for case in range(12000):
            for a, n in regions:
                r.uc.mem_write(a, rng.randbytes(n))
            r.write(obj + 8, "<Q", cfg)
            r.write(cfg + 0x44, "<I", (case // 2) % 2)
            r.write(obj + 0x70, "<I", case % 8)
            r.write(obj + 0xA4, "<B", case % 3)
            r.write(
                digital,
                "<H",
                rng.choice(
                    [0, 1, 4095, 4096, 4097, 65534, 65535, rng.randrange(65536)]
                ),
            )
            for off in (0x31, 0x35, 0x36):
                r.write(digital + off, "<B", rng.randrange(2))
            address = (0x682DA4, 0x683034)[case % 2]
            args = (obj, process, digital, target, source)
            before = [bytes(r.uc.mem_read(a, n)) for a, n in regions]
            run_pressure_helper(r, address, *args)
            expected = [bytes(r.uc.mem_read(a, n)) for a, n in regions]
            for (a, n), data in zip(regions, before):
                r.uc.mem_write(a, data)
            r.call(address, *args)
            for index, ((a, n), data) in enumerate(zip(regions, expected)):
                actual = bytes(r.uc.mem_read(a, n))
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

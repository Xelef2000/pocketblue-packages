import os
import random
import unittest


@unittest.skipUnless(
    os.environ.get("DUO2_STOCK_LIBRARY"), "private oracle not supplied"
)
class ProcessInitOracleTests(unittest.TestCase):
    def test_memory(self):
        from stock_runtime import StockRuntime
        from reference_pen_process_init_hook import run_initialize

        r = StockRuntime(os.environ["DUO2_STOCK_LIBRARY"])
        obj, source, output, cfg, enabled, table0, table1, region0, region1 = [
            r.alloc(n) for n in (0x1568, 0x12F0, 0x180, 0x70, 2, 256, 256, 256, 256)
        ]
        r.write(r.read(0xC2E258, "<Q")[0], "<2H", 64, 64)
        r.write(r.read(0xC2E970, "<Q")[0], "<2Q", region0, region1)
        regions = [
            (obj, 0x1568),
            (source, 0x12F0),
            (output, 0x180),
            (cfg, 0x70),
            (enabled, 2),
            (table0, 256),
            (table1, 256),
            (region0, 256),
            (region1, 256),
        ]
        rng = random.Random(2026110934)
        for case in range(10000):
            for address, size in regions:
                r.uc.mem_write(address, rng.randbytes(size))
            r.write(obj, "<Q", cfg)
            r.write(obj + 0x1538, "<2Q", table0, table1)
            r.write(obj + 0x1558, "<Q", enabled)
            r.write(obj + 0x1550, "<I", case % 4)
            r.write(enabled, "<2B", (case // 4) % 2, (case // 8) % 2)
            r.write(cfg + 0x6C, "<2H", rng.randrange(65), rng.randrange(65))
            r.write(source + 0x18, "<B", case % 8)
            r.write(source + 0x12E9, "<B", case % 3)
            r.write(
                source + 0x12E0,
                "<2B",
                *(rng.choice([255, 0, 63, 64, rng.randrange(256)]) for _ in range(2)),
            )
            before = [bytes(r.uc.mem_read(a, n)) for a, n in regions]
            run_initialize(r, obj, output, source)
            expected = [bytes(r.uc.mem_read(a, n)) for a, n in regions]
            for (a, n), data in zip(regions, before):
                r.uc.mem_write(a, data)
            r.call(0x681AA4, obj, output, source)
            for index, ((a, n), data) in enumerate(zip(regions, expected)):
                self.assertEqual(bytes(r.uc.mem_read(a, n)), data, (case, index))

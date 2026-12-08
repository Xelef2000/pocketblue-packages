import os
import random
import unittest


@unittest.skipUnless(
    os.environ.get("DUO2_STOCK_LIBRARY"), "private oracle not supplied"
)
class BeaconHelpersOracleTests(unittest.TestCase):
    def test_memory(self):
        from stock_runtime import StockRuntime
        from reference_pen_beacon_helpers_hook import run_beacon_helper

        r = StockRuntime(os.environ["DUO2_STOCK_LIBRARY"])
        obj, source, process, beacon, cfg, region0, region1 = [
            r.alloc(n) for n in (0x169A, 0x1348, 0x180, 0x448, 0x70, 256, 256)
        ]
        r.write(r.read(0xC2E258, "<Q")[0], "<2H", 64, 64)
        r.write(r.read(0xC2E970, "<Q")[0], "<2Q", region0, region1)
        regions = [
            (obj, 0x169A),
            (source, 0x1348),
            (process, 0x180),
            (beacon, 0x448),
            (cfg, 0x70),
            (region0, 256),
            (region1, 256),
        ]
        rng = random.Random(2026110939)
        for case in range(12000):
            for a, n in regions:
                r.uc.mem_write(a, rng.randbytes(n))
            r.write(obj + 8, "<Q", cfg)
            r.write(cfg + 0x44, "<I", case % 2)
            r.write(source + 0x18, "<B", case % 8)
            r.write(process + 0xB4, "<I", case % 8)
            r.write(beacon + 0x8E, "<B", case % 2)
            address = (0x68296C, 0x682B70, 0x663508)[case % 3]
            args = (
                (obj, beacon, source, process)
                if address != 0x682B70
                else (obj, process, beacon, 0)
            )
            before = [bytes(r.uc.mem_read(a, n)) for a, n in regions]
            run_beacon_helper(r, address, *args)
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

import os
import random
import unittest


@unittest.skipUnless(
    os.environ.get("DUO2_STOCK_LIBRARY"), "private oracle not supplied"
)
class PressureCombineOracleTests(unittest.TestCase):
    def test_memory(self):
        from stock_runtime import StockRuntime
        from reference_pen_pressure_combine_hook import run_pressure_combine

        r = StockRuntime(os.environ["DUO2_STOCK_LIBRARY"])
        obj, out, source, cfg = [r.alloc(n) for n in (0x48, 0xC8, 0x460, 8)]
        regions = [(obj, 0x48), (out, 0xC8), (source, 0x460), (cfg, 8)]
        rng = random.Random(2026110942)
        for case in range(24000):
            for a, n in regions:
                r.uc.mem_write(a, rng.randbytes(n))
            r.write(obj + 0x40, "<Q", cfg)
            r.write(
                cfg,
                "<f",
                rng.choice(
                    [0.0, 1.0, 100.0, 10000.0, float("nan"), -1.0, float("inf")]
                ),
            )
            r.write(
                out,
                "<H",
                rng.choice([0, 1, 255, 256, 257, 65535, rng.randrange(65536)]),
            )
            r.write(source + 0x316, "<B", case % 2)
            r.write(source + 0x318, "<B", (case // 2) % 2)
            r.write(
                source + 0x2A0,
                "<6i",
                *(
                    rng.choice(
                        [
                            -(2**31),
                            -100,
                            -10,
                            -1,
                            0,
                            1,
                            10,
                            100,
                            101,
                            rng.randrange(-1000, 1000),
                        ]
                    )
                    for _ in range(6)
                ),
            )
            r.write(
                source + 0x2C0,
                "<6B",
                *(rng.choice([0, 1, rng.randrange(256)]) for _ in range(6)),
            )
            r.write(source + 0x2E8, "<i", rng.randrange(-1, 4))
            before = [bytes(r.uc.mem_read(a, n)) for a, n in regions]
            run_pressure_combine(r, obj, out, source)
            expected = [bytes(r.uc.mem_read(a, n)) for a, n in regions]
            for (a, n), data in zip(regions, before):
                r.uc.mem_write(a, data)
            r.call(0x685E50, obj, out, source)
            for index, ((a, n), data) in enumerate(zip(regions, expected)):
                actual = bytes(r.uc.mem_read(a, n))
                if actual != data:
                    import struct

                    print(
                        "INPUT",
                        struct.unpack_from("<H", before[1]),
                        struct.unpack_from("<f", before[3]),
                        struct.unpack_from("<6i", before[2], 0x2A0),
                        before[2][0x2C0:0x2C6].hex(),
                        flush=True,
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

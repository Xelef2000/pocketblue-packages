import os
import random
import unittest


@unittest.skipUnless(
    os.environ.get("DUO2_STOCK_LIBRARY"), "private oracle not supplied"
)
class LegacyInputOracleTests(unittest.TestCase):
    def test_complete_memory(self):
        from stock_runtime import StockRuntime
        from reference_pen_legacy_input_hook import run_legacy_input

        r = StockRuntime(os.environ["DUO2_STOCK_LIBRARY"])
        obj, output, source, cfg, reference, signals = [
            r.alloc(n) for n in (0x40, 16, 0x20, 0x300, 8, 0x600)
        ]
        regions = [
            (obj, 0x40),
            (output, 16),
            (source, 0x20),
            (cfg, 0x300),
            (reference, 8),
            (signals, 0x600),
        ]
        rng = random.Random(2026110935)
        for case in range(12000):
            for address, size in regions:
                r.uc.mem_write(address, rng.randbytes(size))
            r.write(obj + 0x20, "<Q", cfg)
            r.write(
                obj + 0x28,
                "<5B",
                rng.randrange(4),
                rng.randrange(2),
                rng.randrange(256),
                rng.randrange(256),
                rng.randrange(2),
            )
            r.write(obj + 0x30, "<I", rng.randrange(3))
            r.write(obj + 0xA, "<H", rng.choice([0, 1, 12, 13, 14, 65535]))
            r.write(source, "<2Q", reference, signals)
            r.write(source + 0x11, "<B", rng.choice([0, 1, 2, 3, 4, 255]))
            r.write(cfg + 0xE0, "<I", rng.randrange(500))
            r.write(
                cfg + 0x24C,
                "<2B",
                rng.choice([0, 4, 8, 128]),
                rng.choice([0, 4, 8, 128]),
            )
            r.write(source + 0x10, "<B", case % 2)
            before = [bytes(r.uc.mem_read(a, n)) for a, n in regions]
            run_legacy_input(r, obj, output, source)
            expected = [bytes(r.uc.mem_read(a, n)) for a, n in regions]
            for (a, _), data in zip(regions, before):
                r.uc.mem_write(a, data)
            r.call(0x691444, obj, output, source)
            for (a, n), data in zip(regions, expected):
                self.assertEqual(bytes(r.uc.mem_read(a, n)), data, (case, hex(a)))

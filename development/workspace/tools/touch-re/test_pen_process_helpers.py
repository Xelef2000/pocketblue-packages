import os
import random
import unittest


@unittest.skipUnless(
    os.environ.get("DUO2_STOCK_LIBRARY"), "private oracle not supplied"
)
class ProcessHelpersOracleTests(unittest.TestCase):
    def test_memory(self):
        from stock_runtime import StockRuntime
        from reference_pen_process_helpers_hook import run_hover, run_prepare

        r = StockRuntime(os.environ["DUO2_STOCK_LIBRARY"])
        obj, source, output, target, cfg = [
            r.alloc(n) for n in (0x28, 0x12E9, 0x150, 0x68, 0x38)
        ]
        db = r.symbol("_ZN12PenHistoryDb9mInstanceE")
        r.write(r.symbol("_ZN13PenProcessing5mpIirE"), "<Q", cfg)
        regions = [
            (obj, 0x28),
            (source, 0x12E9),
            (output, 0x150),
            (target, 0x68),
            (cfg, 0x38),
            (db, 1),
        ]
        rng = random.Random(2026110933)
        for case in range(10000):
            for addr, size in regions:
                r.uc.mem_write(addr, rng.randbytes(size))
            r.write(source + 0x18, "<B", case % 8)
            high, low = rng.randrange(65536), rng.randrange(65536)
            r.write(cfg + 0x2C, "<I", high)
            r.write(cfg + 0x34, "<I", low)
            for offset in (0x18, 0x20):
                r.write(
                    obj + offset,
                    "<I",
                    rng.choice([high, low, high >> 2, low >> 2, rng.randrange(65536)]),
                )
            before = [bytes(r.uc.mem_read(a, n)) for a, n in regions]
            run_hover(r, obj, output, source)
            run_prepare(r, source, output, target)
            expected = [bytes(r.uc.mem_read(a, n)) for a, n in regions]
            for (a, n), data in zip(regions, before):
                r.uc.mem_write(a, data)
            r.call(0x683450, obj, output, source)
            r.call(0x68D744, obj, source, output, target)
            for index, ((a, n), data) in enumerate(zip(regions, expected)):
                self.assertEqual(bytes(r.uc.mem_read(a, n)), data, (case, index))

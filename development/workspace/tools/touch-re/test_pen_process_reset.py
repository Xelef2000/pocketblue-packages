import os
import random
import unittest


@unittest.skipUnless(
    os.environ.get("DUO2_STOCK_LIBRARY"), "private oracle not supplied"
)
class ProcessResetOracleTests(unittest.TestCase):
    def test_reset_and_no_detection(self):
        from stock_runtime import StockRuntime
        from reference_pen_process_reset_hook import run_process_reset, run_no_detection

        r = StockRuntime(os.environ["DUO2_STOCK_LIBRARY"])
        obj, output, source, cfg, scratch = [
            r.alloc(n) for n in (0x169A, 0x180, 0x1348, 0x300, 0x28)
        ]
        regions = [(obj, 0x169A), (output, 0x180), (source, 0x1348), (cfg, 0x300)]
        rng = random.Random(2026110937)
        for case in range(12000):
            for addr, size in regions:
                r.uc.mem_write(addr, rng.randbytes(size))
            r.write(obj + 0xE38, "<Q", cfg)
            r.write(source + 0x18, "<B", case % 8)
            r.write(source + 0xB8, "<B", rng.randrange(4))
            r.write(obj + 0x68, "<I", rng.randrange(6))
            r.write(
                obj + 0xE40,
                "<5B",
                rng.randrange(4),
                rng.randrange(2),
                rng.randrange(256),
                rng.randrange(256),
                rng.randrange(2),
            )
            r.write(obj + 0xE48, "<I", rng.randrange(3))
            if case % 3 == 0:
                for offset in (0xB58, 0xB98):
                    r.uc.mem_write(source + offset, bytes(28))
            before = [bytes(r.uc.mem_read(a, n)) for a, n in regions]
            if case % 9 == 0:
                run_process_reset(r, obj, output)
            else:
                run_no_detection(r, obj, output, source, scratch)
            expected = [bytes(r.uc.mem_read(a, n)) for a, n in regions]
            for (a, n), data in zip(regions, before):
                r.uc.mem_write(a, data)
            r.call(0x68263C if case % 9 == 0 else 0x681CEC, obj, output, source)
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

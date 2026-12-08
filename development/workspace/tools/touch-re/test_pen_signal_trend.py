import os
import random
import unittest


@unittest.skipUnless(
    os.environ.get("DUO2_STOCK_LIBRARY"), "private oracle not supplied"
)
class SignalTrendTests(unittest.TestCase):
    def test_complete_memory(self):
        from stock_runtime import StockRuntime
        from reference_pen_signal_trend_hook import run_signal_trend

        r = StockRuntime(os.environ["DUO2_STOCK_LIBRARY"])
        sizes = (0xD70, 0x24, 24, 0x980, 256)
        addresses = [r.alloc(n) for n in sizes]
        counts = r.read(0xC2E258, "<Q")[0]
        pointers = r.read(0xC2E970, "<Q")[0]
        r.write(counts, "<2H", 128, 128)
        r.write(pointers, "<2Q", addresses[-1], addresses[-1])
        rng = random.Random(2026110953)
        for case in range(16000):
            for a, n in zip(addresses, sizes):
                r.uc.mem_write(a, rng.randbytes(n))
            obj, powers, table, cfg, lookup = addresses
            r.write(obj + 0x248, "<Q", table)
            r.write(obj + 0x110, "<Q", cfg)
            r.write(obj + 0x254, "<I", rng.randrange(2))
            r.write(obj + 0x240, "<I", rng.choice([1, 3]))
            r.write(obj + 0xE8, "<2I", rng.randrange(7), rng.randrange(7))
            r.write(
                cfg + 0x97C,
                "<I",
                rng.choice([0, 1, 65535, 65536, rng.randrange(65536)]),
            )
            r.uc.mem_write(
                lookup, bytes(rng.choice([0, 1, 2, 255]) for _ in range(256))
            )
            for region in range(3):
                for axis in range(2):
                    low = rng.randrange(120)
                    r.write(
                        table + region * 8 + axis * 2 + 4,
                        "<2B",
                        low,
                        low + rng.randrange(1, 100),
                    )
            args = [
                obj,
                rng.randrange(2),
                powers,
                rng.randrange(256),
                rng.randrange(4),
                rng.randrange(4),
            ]
            before = [bytes(r.uc.mem_read(a, n)) for a, n in zip(addresses, sizes)]
            expected_return = run_signal_trend(r, *args)
            expected = [bytes(r.uc.mem_read(a, n)) for a, n in zip(addresses, sizes)]
            for a, data in zip(addresses, before):
                r.uc.mem_write(a, data)
            actual_return = r.call(0x66E910, *args)
            self.assertEqual(actual_return, expected_return, case)
            for index, (a, n, data) in enumerate(zip(addresses, sizes, expected)):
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
                        ][:12],
                    ),
                )

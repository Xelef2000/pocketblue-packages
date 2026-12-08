import os
import random
import unittest


@unittest.skipUnless(
    os.environ.get("DUO2_STOCK_LIBRARY"), "private oracle not supplied"
)
class SignalCleanTests(unittest.TestCase):
    def test_complete_memory(self):
        from stock_runtime import StockRuntime
        from reference_pen_signal_clean_hook import run_signal_clean

        r = StockRuntime(os.environ["DUO2_STOCK_LIBRARY"])
        sizes = (0xD70, 0x408, 0xE78, 24, 256)
        addresses = [r.alloc(n) for n in sizes]
        counts, pointers = r.read(0xC2E258, "<Q")[0], r.read(0xC2E970, "<Q")[0]
        r.write(counts, "<2H", 128, 128)
        r.write(pointers, "<2Q", addresses[-1], addresses[-1])
        rng = random.Random(2026110957)
        for case in range(18000):
            for a, n in zip(addresses, sizes):
                r.uc.mem_write(a, rng.randbytes(n))
            obj, source, aux, table, lookup = addresses
            r.write(obj + 0x248, "<Q", table)
            r.write(source + 0x2B1, "<4B", 0, 0, 0, 0)
            r.write(obj + 0x240, "<I", rng.choice([1, 3]))
            r.write(obj + 0x254, "<I", rng.randrange(2))
            r.uc.mem_write(
                lookup, bytes(rng.choice([0, 1, 2, 255]) for _ in range(256))
            )
            for region in range(3):
                for axis in range(2):
                    low = rng.randrange(50)
                    r.write(
                        table + region * 8 + axis * 2 + 4,
                        "<2B",
                        low,
                        low + rng.randrange(1, 40),
                    )
            address = (0x67DCE4, 0x67DF18)[case % 2]
            radius = rng.randrange(1, 5 if address == 0x67DCE4 else 6)
            center = 4
            args = [
                obj,
                source,
                aux,
                rng.randrange(2),
                rng.randrange(2),
                center,
                radius,
                rng.randrange(9),
            ]
            before = [bytes(r.uc.mem_read(a, n)) for a, n in zip(addresses, sizes)]
            expected_return = run_signal_clean(r, address, *args)
            expected = [bytes(r.uc.mem_read(a, n)) for a, n in zip(addresses, sizes)]
            for a, data in zip(addresses, before):
                r.uc.mem_write(a, data)
            actual_return = r.call(address, *args)
            if expected_return is not None:
                self.assertEqual(actual_return, expected_return, case)
            for index, (a, n, data) in enumerate(zip(addresses, sizes, expected)):
                actual = bytes(r.uc.mem_read(a, n))
                self.assertEqual(
                    actual,
                    data,
                    (
                        case,
                        hex(address),
                        index,
                        [
                            (hex(i), x, y)
                            for i, (x, y) in enumerate(zip(actual, data))
                            if x != y
                        ][:12],
                    ),
                )

import os
import random
import unittest


@unittest.skipUnless(
    os.environ.get("DUO2_STOCK_LIBRARY"), "private oracle not supplied"
)
class CleanFlowTests(unittest.TestCase):
    def test_complete_memory(self):
        from stock_runtime import StockRuntime
        from reference_pen_clean_flow_hook import run_clean_flow

        r = StockRuntime(os.environ["DUO2_STOCK_LIBRARY"])
        sizes = (0xD70, 0x408, 0xE78, 2, 2, 24, 256)
        addresses = [r.alloc(n) for n in sizes]
        counts, pointers = r.read(0xC2E258, "<Q")[0], r.read(0xC2E970, "<Q")[0]
        r.write(counts, "<2H", 128, 128)
        r.write(pointers, "<2Q", addresses[-1], addresses[-1])
        rng = random.Random(2026110958)
        for case in range(18000):
            for a, n in zip(addresses, sizes):
                r.uc.mem_write(a, rng.randbytes(n))
            obj, source, aux, peaks, enabled, table, lookup = addresses
            r.write(obj + 0x248, "<Q", table)
            r.write(source + 0x2B1, "<4B", 0, 0, 1, 1)
            count = rng.choice([1, 3])
            r.write(obj + 0x240, "<I", count)
            r.write(obj + 0x254, "<I", rng.randrange(2))
            r.write(
                obj + 0xB6E, "<3B", rng.randrange(2), rng.randrange(2), rng.randrange(2)
            )
            r.write(obj + 0xD68, "<B", rng.randrange(2))
            r.write(obj + 0xD2F, "<B", rng.randrange(2))
            r.uc.mem_write(
                lookup,
                bytes(rng.choice(list(range(count)) + [255]) for _ in range(256)),
            )
            for region in range(3):
                for axis in range(2):
                    r.write(
                        table + region * 8 + axis * 2 + 4,
                        "<2B",
                        10 + region * 20,
                        29 + region * 20,
                    )
            for axis in range(2):
                for off in (0x41, 0x43, 0x45, 0x47):
                    r.write(source + off + axis, "<B", rng.randrange(2))
                peak = rng.randrange(7, 74)
                ring = rng.randrange(7, 74)
                r.write(peaks + axis, "<B", peak)
                r.write(aux + 0xE56 + axis, "<B", ring)
                r.write(aux + 0xE60 + axis, "<B", 4)
                for tx, p in enumerate((peak, ring)):
                    r.write(
                        aux + (0x300 if axis == 0 else 0) + tx * 0x30 + 0x2E, "<B", p
                    )
            before = [bytes(r.uc.mem_read(a, n)) for a, n in zip(addresses, sizes)]
            expected_return = run_clean_flow(r, *addresses[:5])
            expected = [bytes(r.uc.mem_read(a, n)) for a, n in zip(addresses, sizes)]
            for a, data in zip(addresses, before):
                r.uc.mem_write(a, data)
            actual_return = r.call(0x66E254, *addresses[:5])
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

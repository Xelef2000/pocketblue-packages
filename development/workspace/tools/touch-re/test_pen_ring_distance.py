import os
import random
import unittest


@unittest.skipUnless(
    os.environ.get("DUO2_STOCK_LIBRARY"), "private oracle not supplied"
)
class RingDistanceTests(unittest.TestCase):
    def test_complete_memory(self):
        from stock_runtime import StockRuntime
        from reference_pen_ring_distance_hook import run_ring_distance
        from extract_pen_decision_program import ALL_SUPPORTED, extract_program

        r = StockRuntime(os.environ["DUO2_STOCK_LIBRARY"])
        programs = {a: extract_program(r, a)[0] for a in ALL_SUPPORTED}
        entries = list(programs)
        sizes = (0xD70, 0x408, 0xE78, 160, 24, 64, 56, 8)
        addresses = [r.alloc(n) for n in sizes]
        obj, source, aux, rows, tree, outer, node, table = addresses
        rng = random.Random(2026110962)
        for case in range(2400):
            for a, n in zip(addresses, sizes):
                r.uc.mem_write(a, bytes(n))
            r.uc.mem_write(obj, rng.randbytes(0xD70))
            model, method = 1, 0
            r.write(obj + 0x28, "<Q", tree)
            r.write(tree + 8, "<Q", outer)
            r.write(outer + 0x20, "<i", model)
            r.write(outer + 0x30, "<Q", node)
            r.write(node + 0x20, "<B", 23)
            r.write(node + 0x28, "<2Q", rng.choice(entries), rng.choice(entries))
            r.write(source + 0x2C8, "<B", 23)
            r.write(obj + 0x240, "<I", 1)
            r.write(obj + 0x248, "<Q", table)
            r.write(table + 4, "<4B", 10, 50, 10, 50)
            r.write(obj + 0x254, "<I", 0)
            r.write(
                obj + 0xB6E, "<3B", rng.randrange(2), rng.randrange(2), rng.randrange(2)
            )
            for off in range(0x860, 0xE40, 8):
                r.write(aux + off, "<d", rng.uniform(-10, 10))
            r.write(
                aux + 0xE44,
                "<4I",
                *(rng.randrange(1, 6) for _ in range(2)),
                *(rng.choice([1, 3, 6, 7]) for _ in range(2)),
            )
            r.write(
                aux + 0xE54,
                "<2B",
                rng.choice([10, 11, 25, 49, 50]),
                rng.choice([10, 11, 25, 49, 50]),
            )
            r.write(aux + 0xE60, "<2B", 4, 4)
            r.write(aux + 0xE6C, "<I", rng.randrange(5))
            r.write(rows, "<20d", *(rng.uniform(-10, 10) for _ in range(20)))
            r.write(source + 0x2B0, "<B", rng.choice([1, 2, 3]))
            r.write(source + 0x2BA, "<2B", rng.randrange(2), rng.randrange(2))
            r.write(aux + 0xE6B, "<B", rng.randrange(2))
            r.write(aux + 0xE44, "<2I", 2, rng.choice([2, 2, 1]))
            args = (obj, source, aux, rows, rows + 8)
            before = [bytes(r.uc.mem_read(a, n)) for a, n in zip(addresses, sizes)]
            expected_return = run_ring_distance(r, programs, *args)
            expected = [bytes(r.uc.mem_read(a, n)) for a, n in zip(addresses, sizes)]
            for a, data in zip(addresses, before):
                r.uc.mem_write(a, data)
            self.assertEqual(r.call(0x67FEE8, *args), expected_return, case)
            for index, (a, n, data) in enumerate(zip(addresses, sizes, expected)):
                actual = bytes(r.uc.mem_read(a, n))
                self.assertEqual(
                    actual,
                    data,
                    (
                        case,
                        index,
                        model,
                        method,
                        [
                            (hex(i), x, y)
                            for i, (x, y) in enumerate(zip(actual, data))
                            if x != y
                        ][:16],
                    ),
                )

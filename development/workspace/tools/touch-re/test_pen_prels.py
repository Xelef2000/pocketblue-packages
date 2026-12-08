import os
import random
import unittest


@unittest.skipUnless(
    os.environ.get("DUO2_STOCK_LIBRARY"), "private oracle not supplied"
)
class PrelsTests(unittest.TestCase):
    def test_complete_memory(self):
        from stock_runtime import StockRuntime
        from reference_pen_prels_hook import run_prels, per_axis, ring_validation

        r = StockRuntime(os.environ["DUO2_STOCK_LIBRARY"])
        sizes = (0xD70, 0x408, 2, 24, 0x600, 0xB20, 0x120, 256, 16, 16, 2)
        addresses = [r.alloc(n) for n in sizes]
        counts, pointers = r.read(0xC2E258, "<Q")[0], r.read(0xC2E970, "<Q")[0]
        r.write(counts, "<2H", 128, 128)
        r.write(pointers, "<2Q", addresses[7], addresses[7])
        rng = random.Random(2026110956)
        for case in range(18000):
            for a, n in zip(addresses, sizes):
                r.uc.mem_write(a, rng.randbytes(n))
            obj, source, peaks, table, raw, cfg, profile, lookup, tip, ring, deltas = (
                addresses
            )
            for offset, pointer in ((0x248, table), (0x110, cfg), (0x10, profile)):
                r.write(obj + offset, "<Q", pointer)
            r.write(source + 0x290, "<Q", raw)
            r.write(source + 0x2B1, "<4B", 0, 0, 0, 0)
            r.write(source + 0x2B7, "<B", rng.randrange(3))
            r.write(obj + 0xF0, "<I", rng.randrange(3))
            r.write(obj + 0x240, "<I", rng.choice([1, 3]))
            r.write(obj + 0x254, "<I", rng.randrange(2))
            r.write(obj + 0xD68, "<B", rng.randrange(2))
            r.write(obj + 0xE8, "<2I", rng.randrange(7), rng.randrange(7))
            r.write(obj + 0x20, "<f", rng.choice([0.0, 10.0, 100.0, float("nan")]))
            r.write(cfg + 0x4E1, "<B", rng.randrange(2))
            for offset in (0xB0C, 0xB14):
                r.write(
                    cfg + offset,
                    "<f",
                    rng.choice([0.0, 45.0, 90.0, 180.0, float("nan")]),
                )
            r.write(cfg + 0x97C, "<I", rng.choice([0, 30000, 65536]))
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
            for axis, bank in enumerate((0x300, 0)):
                peak = rng.randrange(2, 100)
                r.write(peaks + axis, "<B", peak)
                r.write(raw + bank + 0x2E, "<b", peak)
                r.write(deltas + axis, "<b", rng.randrange(-2, 3))
            for pointer in (tip, ring):
                r.write(pointer, "<2d", rng.random() * 20, rng.random() * 20)
            variant = case % 3
            if variant == 0:
                address, function, args = (
                    0x66D5EC,
                    run_prels,
                    [obj, source, peaks, rng.randrange(4)],
                )
            elif variant == 1:
                axis = rng.randrange(2)
                address, function, args = (
                    0x67D9EC,
                    per_axis,
                    [
                        obj,
                        axis,
                        source,
                        r.read(peaks + axis, "<B")[0],
                        rng.randrange(4),
                    ],
                )
            else:
                address, function, args = (
                    0x66D490,
                    ring_validation,
                    [obj, source, tip, ring, peaks, deltas],
                )
            before = [bytes(r.uc.mem_read(a, n)) for a, n in zip(addresses, sizes)]
            expected_return = function(r, *args)
            expected = [bytes(r.uc.mem_read(a, n)) for a, n in zip(addresses, sizes)]
            for a, data in zip(addresses, before):
                r.uc.mem_write(a, data)
            actual_return = r.call(address, *args)
            self.assertEqual(actual_return, expected_return, (case, hex(address)))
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

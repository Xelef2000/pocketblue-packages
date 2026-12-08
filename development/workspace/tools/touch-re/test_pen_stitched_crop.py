import os
import random
import unittest


@unittest.skipUnless(
    os.environ.get("DUO2_STOCK_LIBRARY"), "private oracle not supplied"
)
class StitchedCropTests(unittest.TestCase):
    def test_complete_memory(self):
        from stock_runtime import StockRuntime
        from reference_pen_stitched_crop_hook import run_stitched_crop

        r = StockRuntime(os.environ["DUO2_STOCK_LIBRARY"])
        sizes = (0xD68, 0x408, 2, 24, 0x600, 4, 64)
        addresses = [r.alloc(n) for n in sizes]
        counts = r.read(0xC2E258, "<Q")[0]
        pointers = r.read(0xC2E970, "<Q")[0]
        r.write(counts, "<2H", 64, 64)
        r.write(pointers, "<2Q", addresses[-1], addresses[-1])
        rng = random.Random(2026110952)
        for case in range(16000):
            for a, n in zip(addresses, sizes):
                r.uc.mem_write(a, rng.randbytes(n))
            obj, source, peaks, table, raw, roi, lookup = addresses
            r.write(obj + 0x248, "<Q", table)
            r.write(source + 0x290, "<Q", raw)
            r.write(source + 0x298, "<Q", roi)
            r.write(obj + 0x240, "<I", rng.choice([1, 3]))
            r.write(obj + 0x254, "<I", case % 2)
            r.write(source + 0x2BC, "<B", int(case % 7 != 0))
            r.write(source + 0x2B1, "<4B", 0, 0, 0, 0)
            r.write(peaks, "<2B", rng.randrange(80), rng.randrange(80))
            r.uc.mem_write(lookup, bytes(rng.choice([0, 1, 2, 255]) for _ in range(64)))
            for region in range(3):
                for axis in range(2):
                    low = rng.randrange(25)
                    r.write(
                        table + region * 8 + axis * 2 + 4,
                        "<2B",
                        low,
                        low + rng.randrange(1, 16),
                    )
            r.write(
                roi,
                "<4B",
                rng.randrange(5),
                rng.randrange(25, 41),
                rng.randrange(5),
                rng.randrange(25, 41),
            )
            for bank in (0, 0x300):
                start = rng.randrange(25)
                r.write(raw + bank + 0x2C, "<2b", start, start + 8)
            transmitter = rng.randrange(2)
            before = [bytes(r.uc.mem_read(a, n)) for a, n in zip(addresses, sizes)]
            run_stitched_crop(r, obj, source, peaks, transmitter)
            expected = [bytes(r.uc.mem_read(a, n)) for a, n in zip(addresses, sizes)]
            for a, data in zip(addresses, before):
                r.uc.mem_write(a, data)
            r.call(0x66C860, obj, source, peaks, transmitter)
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

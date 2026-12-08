import os
import random
import unittest


@unittest.skipUnless(
    os.environ.get("DUO2_STOCK_LIBRARY"), "private oracle not supplied"
)
class PressureIndexTests(unittest.TestCase):
    def test_complete_memory(self):
        from stock_runtime import StockRuntime
        from reference_pen_pressure_index_hook import run_pressure_index

        r = StockRuntime(os.environ["DUO2_STOCK_LIBRARY"])
        sizes = (0x48, 0x460, 0x300, 8)
        addresses = [r.alloc(n) for n in sizes]
        rng = random.Random(2026110946)
        table = bytes(r.uc.mem_read(r.read(0xC2E968, "<Q")[0], 120))
        for case in range(24000):
            for a, n in zip(addresses, sizes):
                r.uc.mem_write(a, rng.randbytes(n))
            obj, output, raw, cfg = addresses
            r.write(obj + 0x40, "<Q", cfg)
            address = (0x685570, 0x685660)[case % 2]
            axis = rng.randrange(2)
            if address == 0x685570:
                r.write(cfg + 4, "<2B", 0, 15)
                r.write(obj + 0x18, "<B", rng.randrange(16))
                r.write(output + 0x34 + axis * 4, "<I", rng.randrange(65536))
            else:
                pair = rng.randrange(10)
                r.write(obj + 0x18, "<2B", table[pair], table[pair + 10])
                r.write(obj + 8, "<I", rng.choice([0, 1, 2**32 - 1]))
                r.write(obj + 0x14, "<I", rng.choice([0, 1, 2**32 - 1]))
                for i in range(16):
                    r.write(
                        raw + i * 0x30 + 4,
                        "<I",
                        rng.choice([0, 1, 2**32 - 1, rng.randrange(2**32)]),
                    )
            before = [bytes(r.uc.mem_read(a, n)) for a, n in zip(addresses, sizes)]
            run_pressure_index(r, address, obj, output, raw, axis)
            expected = [bytes(r.uc.mem_read(a, n)) for a, n in zip(addresses, sizes)]
            for a, data in zip(addresses, before):
                r.uc.mem_write(a, data)
            r.call(address, obj, output, raw, axis)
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
                        ][:10],
                    ),
                )

import os
import random
import unittest


@unittest.skipUnless(
    os.environ.get("DUO2_STOCK_LIBRARY"), "private oracle not supplied"
)
class HoverComTests(unittest.TestCase):
    def test_complete_memory(self):
        from stock_runtime import StockRuntime
        from reference_pen_hover_com_hook import run_hover_com

        r = StockRuntime(os.environ["DUO2_STOCK_LIBRARY"])
        sizes = (0xD68, 0x408, 4, 4, 0x600)
        addresses = [r.alloc(n) for n in sizes]
        rng = random.Random(2026110943)
        for case in range(16000):
            for a, n in zip(addresses, sizes):
                r.uc.mem_write(a, rng.randbytes(n))
            obj, source, x, y, raw = addresses
            r.write(source + 0x2B1, "<2B", rng.randrange(16), rng.randrange(16))
            for axis, offset in enumerate((0x170, 0x194)):
                values = [
                    rng.choice([0, 1, 0xFFFFFFFF, rng.randrange(2**32)])
                    for _ in range(5)
                ]
                if case % 7 == axis:
                    values = [values[0]] * 5
                r.write(obj + offset, "<5I", *values)
            before = [bytes(r.uc.mem_read(a, n)) for a, n in zip(addresses, sizes)]
            run_hover_com(r, *addresses)
            expected = [bytes(r.uc.mem_read(a, n)) for a, n in zip(addresses, sizes)]
            for a, data in zip(addresses, before):
                r.uc.mem_write(a, data)
            r.call(0x667ED8, *addresses)
            for index, (a, n, data) in enumerate(zip(addresses, sizes, expected)):
                self.assertEqual(bytes(r.uc.mem_read(a, n)), data, (case, index))

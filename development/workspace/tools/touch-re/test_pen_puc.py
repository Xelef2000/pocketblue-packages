import os
import random
import unittest


@unittest.skipUnless(
    os.environ.get("DUO2_STOCK_LIBRARY"), "private oracle not supplied"
)
class PucTests(unittest.TestCase):
    def test_complete_memory(self):
        from stock_runtime import StockRuntime
        from reference_pen_puc_hook import run_puc

        r = StockRuntime(os.environ["DUO2_STOCK_LIBRARY"])
        sizes = (0xD68, 0x408, 0x4E8)
        addresses = [r.alloc(n) for n in sizes]
        rng = random.Random(2026110944)
        for case in range(16000):
            for a, n in zip(addresses, sizes):
                r.uc.mem_write(a, rng.randbytes(n))
            obj, source, config = addresses
            r.write(obj + 0x110, "<Q", config)
            r.write(source + 0x2B0, "<B", rng.choice([0, 1, 2, 3, 255]))
            r.write(config + 0x4E1, "<B", rng.randrange(2))
            for axis in range(2):
                r.write(obj + 0x938 + axis, "<B", rng.choice([0, 1, 20, 255]))
                r.write(obj + 0xE8 + axis * 4, "<I", rng.randrange(7))
                for offset in (0x41, 0x43, 0x45, 0x47, 0x49, 0x4B):
                    r.write(source + offset + axis, "<B", rng.randrange(2))
            before = [bytes(r.uc.mem_read(a, n)) for a, n in zip(addresses, sizes)]
            run_puc(r, obj, source)
            expected = [bytes(r.uc.mem_read(a, n)) for a, n in zip(addresses, sizes)]
            for a, data in zip(addresses, before):
                r.uc.mem_write(a, data)
            r.call(0x666EBC, obj, source)
            for index, (a, n, data) in enumerate(zip(addresses, sizes, expected)):
                self.assertEqual(bytes(r.uc.mem_read(a, n)), data, (case, index))

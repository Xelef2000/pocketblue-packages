import os
import random
import unittest


@unittest.skipUnless(
    os.environ.get("DUO2_STOCK_LIBRARY"), "private oracle not supplied"
)
class LsTransferTests(unittest.TestCase):
    def test_complete_memory(self):
        from stock_runtime import StockRuntime
        from reference_pen_ls_transfer_hook import run_ls_transfer

        r = StockRuntime(os.environ["DUO2_STOCK_LIBRARY"])
        sizes = (0xD68, 0x50, 0xE78, 0x408, 0x128, 2, 2, 0x600)
        addresses = [r.alloc(n) for n in sizes]
        rng = random.Random(2026110951)
        for case in range(16000):
            for a, n in zip(addresses, sizes):
                r.uc.mem_write(a, rng.randbytes(n))
            obj, coords, aux, source, out, centers, alternate, raw = addresses
            r.write(source + 0x290, "<Q", raw)
            r.write(centers, "<2B", rng.randrange(2), rng.randrange(2))
            r.write(aux + 0xE58, "<2I", rng.randrange(4), rng.randrange(4))
            r.write(aux + 0xE6A, "<2B", rng.randrange(2), rng.randrange(2))
            r.write(aux + 0x618, "<B", rng.randrange(2))
            r.write(obj + 0xD2F, "<B", rng.randrange(2))
            address = (0x66DF58, 0x66FFD8)[case % 2]
            args = (
                [obj, coords, aux, source, out, centers, alternate, rng.randrange(4)]
                if address == 0x66DF58
                else [obj, aux, source, out, centers]
            )
            before = [bytes(r.uc.mem_read(a, n)) for a, n in zip(addresses, sizes)]
            run_ls_transfer(r, address, args)
            expected = [bytes(r.uc.mem_read(a, n)) for a, n in zip(addresses, sizes)]
            for a, data in zip(addresses, before):
                r.uc.mem_write(a, data)
            r.call(address, *args)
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
                        ][:16],
                    ),
                )

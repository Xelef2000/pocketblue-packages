import os
import random
import struct
import unittest


@unittest.skipUnless(
    os.environ.get("DUO2_STOCK_LIBRARY"), "private oracle not supplied"
)
class BorderComTests(unittest.TestCase):
    def test_complete_memory(self):
        from stock_runtime import StockRuntime
        from reference_pen_border_com_hook import run_border_com
        from unicorn import arm64_const as arm

        r = StockRuntime(os.environ["DUO2_STOCK_LIBRARY"])
        sizes = (0xD70, 0x408, 8, 16, 48, 32)
        addresses = [r.alloc(n) for n in sizes]
        obj, source, table, mapping, coefficients, config = addresses
        rng = random.Random(2026110968)
        for case in range(24000):
            for a, n in zip(addresses, sizes):
                r.uc.mem_write(a, rng.randbytes(n))
            r.write(obj + 0x10, "<Q", config)
            r.write(config + 0xC, "<2f", rng.uniform(0, 3e5), rng.uniform(0, 3e5))
            r.write(obj + 0x100, "<f", rng.uniform(0, 4))
            r.write(obj + 0x248, "<Q", table)
            r.write(table + 4, "<4B", 10, 50, 10, 50)
            r.write(obj + 0xD4, "<4B", 10, 50, 10, 50)
            r.write(obj + 0xB74, "<2B", 29, 30)
            r.write(obj + 0x254, "<I", rng.randrange(2))
            r.write(source + 0x2BC, "<B", rng.randrange(2))
            r.write(source + 0x2B9, "<B", rng.randrange(2))
            r.write(source + 0x2B0, "<B", rng.randrange(6))
            r.write(obj + 8, "<I", rng.randrange(4))
            r.write(obj + 0x838, "<2Q", mapping, mapping)
            r.uc.mem_write(
                mapping,
                bytes(
                    rng.randrange(6) if i % 3 != 2 else rng.randrange(10, 51)
                    for i in range(16)
                ),
            )
            r.write(coefficients, "<12f", *(rng.uniform(-2, 2) for _ in range(12)))
            for off in range(0x848, 0x938, 8):
                r.write(obj + off, "<Q", coefficients + ((off - 0x848) // 8 % 6) * 8)
            for axis in range(2):
                r.write(
                    obj + axis * 0x24 + 0x174,
                    "<3I",
                    *(rng.randrange(0x100000000) if case % 7 else 0 for _ in range(3)),
                )
            args = (
                obj,
                source,
                rng.choice([10, 50, 29, 30, 25, 255]),
                rng.randrange(256),
                rng.randrange(2),
            )
            before = [bytes(r.uc.mem_read(a, n)) for a, n in zip(addresses, sizes)]
            value = run_border_com(r, *args)
            expected = [bytes(r.uc.mem_read(a, n)) for a, n in zip(addresses, sizes)]
            for a, data in zip(addresses, before):
                r.uc.mem_write(a, data)
            r.call(0x670DD0, *args)
            self.assertEqual(
                r.uc.reg_read(arm.UC_ARM64_REG_D0),
                struct.unpack("<Q", struct.pack("<d", value))[0],
                (case, args),
            )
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
                        ][:16],
                    ),
                )

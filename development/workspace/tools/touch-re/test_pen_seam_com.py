import math
import os
import random
import struct
import unittest


@unittest.skipUnless(
    os.environ.get("DUO2_STOCK_LIBRARY"), "private oracle not supplied"
)
class SeamComTests(unittest.TestCase):
    def test_complete_memory(self):
        from stock_runtime import StockRuntime
        from reference_pen_seam_com_hook import run_seam_com
        from unicorn import arm64_const as arm

        r = StockRuntime(os.environ["DUO2_STOCK_LIBRARY"])
        sizes = (0xD68, 0x128, 0x408, 0x600, 0x40, 0x70, 16, 16, 0x140)
        addresses = [r.alloc(n) for n in sizes]

        def power(single=False):
            fmt, integer = ("<f", "<I") if single else ("<d", "<Q")
            regs = (
                (arm.UC_ARM64_REG_S0, arm.UC_ARM64_REG_S1)
                if single
                else (arm.UC_ARM64_REG_D0, arm.UC_ARM64_REG_D1)
            )
            values = [
                struct.unpack(fmt, struct.pack(integer, r.uc.reg_read(reg)))[0]
                for reg in regs
            ]
            result = math.pow(*values)
            r.uc.reg_write(regs[0], struct.unpack(integer, struct.pack(fmt, result))[0])

        r.callbacks["pow"] = lambda *unused: power()
        r.callbacks["powf"] = lambda *unused: power(True)
        rng = random.Random(2026110948)
        for case in range(16000):
            for a, n in zip(addresses, sizes):
                r.uc.mem_write(a, rng.randbytes(n))
            obj, out, source, raw, cfg, geometry, table0, table1, coefficients = (
                addresses
            )
            for offset, pointer in (
                (0x118, cfg),
                (0x108, geometry),
                (0x838, table0),
                (0x840, table1),
                (0x10, coefficients),
            ):
                r.write(obj + offset, "<Q", pointer)
            r.write(source + 0x290, "<Q", raw)
            r.write(source + 0x2BC, "<B", int(case % 11 != 0))
            r.write(source + 0x2B9, "<B", int(case % 13 == 0))
            r.write(source + 0x2B1, "<2B", 0, 0)
            r.write(obj + 0x254, "<I", case % 2)
            r.write(obj + 0xB74, "<2B", 4, 5)
            r.write(obj + 0xB76, "<2H", 1000, 2000)
            r.write(obj + 0xB72, "<B", rng.randrange(2))
            r.write(obj + 0xF0, "<I", rng.randrange(3))
            r.write(out + 0x82, "<B", rng.randrange(2))
            r.write(obj + 0xE8, "<2I", rng.randrange(6), rng.randrange(6))
            for bank in (0, 0x300):
                r.write(raw + bank + 0x2E, "<b", rng.choice([4, 5, 6, -1]))
                for offset in (0xE, 0x10, 0x12, 0x20, 0x22, 0x24):
                    r.write(raw + bank + offset, "<h", rng.randrange(1, 32768))
            for offset in (8, 12, 16, 20):
                r.write(cfg + offset, "<f", rng.choice([0.4, 0.5, 0.7, 1.0]))
            for offset in (0x20, 0x24, 0x28, 0x2C):
                r.write(cfg + offset, "<f", rng.uniform(-10000, 10000))
            r.write(cfg + 0x30, "<f", rng.choice([0.0, 1.0, 2.0, 0.5, 1.5]))
            r.write(geometry + 0x60, "<2f", rng.random() * 1000, rng.random() * 1000)
            for offset in range(0x118, 0x130, 4):
                r.write(coefficients + offset, "<f", rng.choice([0.0, 1.0, 2.0, 0.5]))
            before = [bytes(r.uc.mem_read(a, n)) for a, n in zip(addresses, sizes)]
            run_seam_com(r, obj, out, source)
            expected = [bytes(r.uc.mem_read(a, n)) for a, n in zip(addresses, sizes)]
            for a, data in zip(addresses, before):
                r.uc.mem_write(a, data)
            r.call(0x66B260, obj, out, source)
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
                        ][:10],
                    ),
                )

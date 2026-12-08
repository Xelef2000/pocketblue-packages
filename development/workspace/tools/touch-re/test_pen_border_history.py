import os
import random
import unittest


@unittest.skipUnless(
    os.environ.get("DUO2_STOCK_LIBRARY"), "private oracle not supplied"
)
class BorderHistoryTests(unittest.TestCase):
    def test_complete_memory(self):
        from stock_runtime import StockRuntime
        from reference_pen_border_history_hook import run_border_history, ADDRESSES
        from unicorn import arm64_const as arm

        r = StockRuntime(os.environ["DUO2_STOCK_LIBRARY"])
        sizes = (0x30, 0x408, 0x128, 0xE78, 8)
        addresses = [r.alloc(n) for n in sizes]
        fpregs = (
            arm.UC_ARM64_REG_D0,
            arm.UC_ARM64_REG_D1,
            arm.UC_ARM64_REG_D2,
            arm.UC_ARM64_REG_D3,
        )
        rng = random.Random(2026110949)
        for case in range(24000):
            for a, n in zip(addresses, sizes):
                r.uc.mem_write(a, rng.randbytes(n))
            obj, source, out, aux, scenario = addresses
            address = ADDRESSES[case % 6]
            kind = rng.randrange(3)
            r.write(
                obj,
                "<2I",
                rng.choice([0, 1, 2, 0xFFFFFFFF]),
                rng.choice([0, 1, 8, 0xFFFFFFFF]),
            )
            r.write(obj + 8, "<B", rng.randrange(2))
            r.write(
                obj + 0x10,
                "<4d",
                *(rng.choice([-1.0, 0.0, 3.0, float("nan")]) for _ in range(4)),
            )
            r.write(source + 0x2B0, "<B", rng.randrange(4))
            r.write(out + 0x6C, "<2I", rng.randrange(6), rng.randrange(6))
            r.write(out + 0x85, "<B", rng.randrange(2))
            for offset in (0xE44, 0xE48, 0xE4C, 0xE50):
                r.write(aux + offset, "<I", rng.randrange(11))
            r.write(aux + 0xE70, "<I", rng.randrange(2))
            fp = [rng.getrandbits(64) for _ in range(4)]
            args = [
                obj,
                source,
                out,
                rng.randrange(3),
                rng.randrange(4),
                rng.randrange(4),
            ]
            if address == 0x69CF1C:
                args = [obj, out, aux, scenario, kind]
            elif address == 0x69CFD0:
                args = [obj, aux, kind]
            elif address == 0x69D264:
                args = [obj, kind]
            before = [bytes(r.uc.mem_read(a, n)) for a, n in zip(addresses, sizes)]
            result, returned = run_border_history(r, address, args, fp)
            expected = [bytes(r.uc.mem_read(a, n)) for a, n in zip(addresses, sizes)]
            for a, data in zip(addresses, before):
                r.uc.mem_write(a, data)
            for reg, value in zip(fpregs, fp):
                r.uc.reg_write(reg, value)
            actual_return = r.call(address, *args)
            if result is not None:
                self.assertEqual(actual_return, result, case)
            if returned is not None:
                self.assertEqual(
                    tuple(r.uc.reg_read(reg) for reg in fpregs), returned, case
                )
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

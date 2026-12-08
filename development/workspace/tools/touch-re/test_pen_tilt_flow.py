import os
import random
import struct
import unittest


@unittest.skipUnless(
    os.environ.get("DUO2_STOCK_LIBRARY"), "private oracle not supplied"
)
class TiltFlowTests(unittest.TestCase):
    def test_complete_memory(self):
        from stock_runtime import StockRuntime
        from reference_pen_tilt_flow_hook import run_tilt_flow
        from unicorn import arm64_const as arm

        r = StockRuntime(os.environ["DUO2_STOCK_LIBRARY"])

        def host_atan2(*unused):
            import math

            values = [
                struct.unpack("<d", struct.pack("<Q", r.uc.reg_read(reg)))[0]
                for reg in (arm.UC_ARM64_REG_D0, arm.UC_ARM64_REG_D1)
            ]
            r.uc.reg_write(
                arm.UC_ARM64_REG_D0,
                struct.unpack("<Q", struct.pack("<d", math.atan2(*values)))[0],
            )

        r.callbacks["atan2"] = host_atan2
        from extract_pen_decision_program import ALL_SUPPORTED, extract_program

        programs = {a: extract_program(r, a)[0] for a in ALL_SUPPORTED}
        entries = list(programs)
        scratch = r.alloc(16)
        sizes = (0xD70, 0x128, 2, 0x500, 0x100, 0x408, 0xE78, 24, 64, 56)
        addresses = [r.alloc(n) for n in sizes]
        obj, out, peaks, cfg, geometry, source, aux, tree, outer, node = addresses
        rng = random.Random(2026110963)
        for case in range(6000):
            for a, n in zip(addresses, sizes):
                r.uc.mem_write(a, rng.randbytes(n))
            for a, n in zip((tree, outer, node), (24, 64, 56)):
                r.uc.mem_write(a, bytes(n))
            r.write(obj + 0x28, "<Q", tree)
            r.write(tree + 8, "<Q", outer if case % 7 else 0)
            r.write(outer + 0x20, "<i", 1)
            r.write(outer + 0x30, "<Q", node if case % 11 else 0)
            r.write(node + 0x20, "<B", 23)
            r.write(node + 0x28, "<2Q", rng.choice(entries), rng.choice(entries))
            r.write(source + 0x2C8, "<B", 23)
            r.write(source + 0x2B0, "<B", rng.choice([1, 2, 3]))
            r.write(source + 0x2BA, "<2B", rng.randrange(2), rng.randrange(2))
            r.write(aux + 0xE6B, "<B", rng.randrange(2))
            r.write(aux + 0xE44, "<2I", 2, rng.choice([2, 2, 1]))
            for off in range(0x860, 0xE40, 8):
                r.write(aux + off, "<d", rng.uniform(-10, 10))
            r.write(obj + 0xE8, "<2I", *(rng.choice([1, 2, 2, 4, 5]) for _ in range(2)))
            r.write(obj + 0xD2F, "<2B", rng.choice([1, 1, 0]), rng.choice([0, 0, 1]))
            r.write(cfg + 0x4E1, "<B", rng.choice([0, 1, 1]))
            r.write(obj + 0x110, "<Q", cfg)
            r.write(obj + 0x108, "<Q", geometry)
            r.write(obj + 0x18, "<f", rng.uniform(0, 0.2))
            r.write(obj + 0x26C, "<2b", rng.randrange(-3, 4), rng.randrange(-3, 4))
            r.write(obj + 0xD4, "<4B", 10, 60, 10, 60)
            r.write(obj + 0xB6E, "<2B", rng.randrange(2), rng.randrange(2))
            r.write(cfg + 0x4CC, "<2f", rng.uniform(0, 4), rng.uniform(0, 4))
            r.write(geometry + 0x58, "<2f", rng.uniform(0.1, 3), rng.uniform(0.1, 3))
            r.write(peaks, "<2B", rng.randrange(10, 61), rng.randrange(10, 61))
            r.write(
                obj + 0xA10,
                "<18d",
                *(rng.uniform(0, 100) if case % 5 else 42.0 for _ in range(18)),
            )
            xy = [rng.uniform(8, 62), rng.uniform(8, 62)]
            before = [bytes(r.uc.mem_read(a, n)) for a, n in zip(addresses, sizes)]
            run_tilt_flow(r, programs, scratch, obj, source, aux, out, peaks, *xy)
            expected = [bytes(r.uc.mem_read(a, n)) for a, n in zip(addresses, sizes)]
            for a, data in zip(addresses, before):
                r.uc.mem_write(a, data)
            for reg, value in zip((arm.UC_ARM64_REG_D0, arm.UC_ARM64_REG_D1), xy):
                r.uc.reg_write(reg, struct.unpack("<Q", struct.pack("<d", value))[0])
            r.call(0x6702A4, obj, source, aux, out, peaks)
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

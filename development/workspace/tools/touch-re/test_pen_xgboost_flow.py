import math
import os
import random
import struct
import unittest


@unittest.skipUnless(
    os.environ.get("DUO2_STOCK_LIBRARY"), "private oracle not supplied"
)
class XgboostFlowTests(unittest.TestCase):
    def test_complete_memory(self):
        from stock_runtime import StockRuntime
        from reference_pen_xgboost_flow_hook import run_xgboost_flow
        from unicorn import arm64_const as arm

        r = StockRuntime(os.environ["DUO2_STOCK_LIBRARY"])

        def double(reg):
            return struct.unpack("<d", struct.pack("<Q", r.uc.reg_read(reg)))[0]

        def power(*unused):
            result = math.pow(double(arm.UC_ARM64_REG_D0), double(arm.UC_ARM64_REG_D1))
            r.uc.reg_write(
                arm.UC_ARM64_REG_D0, struct.unpack("<Q", struct.pack("<d", result))[0]
            )

        def sincos(sine, cosine, *unused):
            angle = double(arm.UC_ARM64_REG_D0)
            r.write(sine, "<d", math.sin(angle))
            r.write(cosine, "<d", math.cos(angle))

        def atan2(*unused):
            value = math.atan2(double(arm.UC_ARM64_REG_D0), double(arm.UC_ARM64_REG_D1))
            r.uc.reg_write(
                arm.UC_ARM64_REG_D0, struct.unpack("<Q", struct.pack("<d", value))[0]
            )

        r.callbacks.update(pow=power, sincos=sincos, atan2=atan2)
        from extract_pen_decision_program import ALL_SUPPORTED, extract_program

        programs = {a: extract_program(r, a)[0] for a in ALL_SUPPORTED}
        entries = list(programs)
        scratch = r.alloc(16)
        sizes = (
            0xD70,
            0x408,
            0xE78,
            0x600,
            0x140,
            8,
            16,
            8,
            0x80,
            16,
            24,
            256,
            56,
            160,
        )
        addresses = [r.alloc(n) for n in sizes]
        (
            obj,
            source,
            aux,
            raw,
            config,
            table,
            mapping,
            coefficient,
            geometry,
            distance,
            tree,
            nodes,
            node,
            rows,
        ) = addresses
        rng = random.Random(2026110966)
        for case in range(3000):
            for a, n in zip(addresses, sizes):
                r.uc.mem_write(a, rng.randbytes(n))
            r.uc.mem_write(tree, bytes(24))
            r.uc.mem_write(nodes, bytes(256))
            r.uc.mem_write(node, bytes(56))
            r.write(obj + 0x28, "<Q", tree)
            r.write(tree + 8, "<Q", nodes)
            for index, key in enumerate((0, 2, 3, 4)):
                outer = nodes + index * 64
                r.write(outer + 0x20, "<i", key)
                r.write(outer + 0x30, "<Q", node)
                if index < 3:
                    r.write(outer + 8, "<Q", outer + 64)
            r.write(node + 0x20, "<B", 23)
            r.write(node + 0x28, "<2Q", rng.choice(entries), rng.choice(entries))
            r.write(source + 0x2C8, "<B", 23)
            r.write(rows, "<20d", *(rng.uniform(10, 50) for _ in range(20)))
            r.write(aux + 0xE10, "<2d", 10.0, 10.0)
            r.write(
                obj + 0xB6E, "<3B", rng.randrange(2), rng.randrange(2), rng.randrange(2)
            )
            r.write(obj + 0x10, "<Q", config)
            r.write(obj + 0x108, "<Q", geometry)
            r.write(geometry + 0x58, "<2f", 0.5, 0.7)
            r.write(obj + 0x18, "<f", 0.1)
            r.write(obj + 0x1C, "<B", rng.randrange(3))
            r.write(obj + 0xD2F, "<B", rng.randrange(2))
            r.write(obj + 0xE8, "<2I", rng.randrange(1, 5), rng.randrange(1, 5))
            r.write(
                aux + 0x600,
                "<2d2IB",
                rng.choice([3.0, 1.0]),
                rng.choice([3.0, 1.0]),
                rng.randrange(3),
                rng.randrange(3),
                rng.randrange(2),
            )
            r.write(aux + 0xE62, "<2b", rng.randrange(-2, 3), rng.randrange(-2, 3))
            r.write(
                aux + 0xE64,
                "<2B",
                rng.choice([10, 11, 25, 49, 50]),
                rng.choice([10, 11, 25, 49, 50]),
            )
            r.write(aux + 0xE68, "<2b", rng.randrange(-2, 3), rng.randrange(-2, 3))
            r.write(aux + 0xE00, "<2d", rng.uniform(10, 50), rng.uniform(10, 50))
            r.write(aux + 0x860, "<10d", *(rng.random() for _ in range(10)))
            r.write(distance, "<2d", rng.uniform(-2, 2), rng.uniform(-2, 2))
            r.write(config + 0x128, "<f", rng.uniform(1, 5))
            r.write(source + 0x3F4, "<f", rng.uniform(1, 5))
            r.write(obj + 0x240, "<I", 1)
            r.write(obj + 0x248, "<Q", table)
            r.write(obj + 0x254, "<I", 0)
            r.write(table + 4, "<4B", 10, 50, 10, 50)
            r.write(obj + 0x838, "<2Q", mapping, mapping)
            r.uc.mem_write(mapping, bytes(16))
            r.write(coefficient, "<2f", rng.uniform(-2, 2), rng.uniform(-2, 2))
            for off in range(0x848, 0x938, 8):
                r.write(obj + off, "<Q", coefficient)
            r.write(obj + 8, "<I", rng.randrange(4))
            r.write(source + 0x290, "<Q", raw)
            r.write(source + 0x2B0, "<5B", rng.randrange(3), 0, 0, 1, 1)
            r.write(
                source + 0x2B7,
                "<3B",
                rng.randrange(4),
                rng.randrange(4),
                rng.randrange(2),
            )
            for axis in range(2):
                peak = rng.choice([10, 11, 25, 49, 50])
                for tx in range(2):
                    r.write(
                        raw + (0x300 if axis == 0 else 0) + tx * 0x30 + 0x2E, "<B", peak
                    )
                r.write(aux + 0xE54 + axis, "<B", peak)
                r.write(aux + 0xE60 + axis, "<B", 4)
                r.write(aux + 0xDF0 + axis * 8, "<d", peak + rng.uniform(-1, 1))
            r.write(
                aux + 0xE44,
                "<4I",
                *(rng.choice([1, 2, 3]) for _ in range(2)),
                *(rng.choice([1, 6, 7]) for _ in range(2)),
            )
            r.write(aux + 0x940, "<6d", *(rng.random() for _ in range(6)))
            r.write(aux + 0xDB0, "<3B", *(rng.randrange(2) for _ in range(3)))
            args = (obj, source, aux, rows, rng.randrange(2), rng.randrange(2))
            before = [bytes(r.uc.mem_read(a, n)) for a, n in zip(addresses, sizes)]
            run_xgboost_flow(r, programs, scratch, *args)
            expected = [bytes(r.uc.mem_read(a, n)) for a, n in zip(addresses, sizes)]
            for a, data in zip(addresses, before):
                r.uc.mem_write(a, data)
            r.call(0x66F72C, *args)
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

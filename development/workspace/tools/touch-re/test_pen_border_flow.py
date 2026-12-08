import os
import random
import unittest


@unittest.skipUnless(
    os.environ.get("DUO2_STOCK_LIBRARY"), "private oracle not supplied"
)
class BorderFlowOracleTests(unittest.TestCase):
    def test_complete_memory_and_return(self):
        from stock_runtime import StockRuntime
        from reference_pen_border_flow_hook import run_border

        r = StockRuntime(os.environ["DUO2_STOCK_LIBRARY"])
        obj, cfg, buffers, bounds = [r.alloc(n) for n in (0x110, 0x20, 0xC90, 16)]
        nodes = [r.alloc(0xC8) for _ in range(8)]
        regions = [(obj, 0x110), (cfg, 0x20), (buffers, 0xC90), (bounds, 16)] + [
            (n, 0xC8) for n in nodes
        ]
        rng = random.Random(2026110920)
        for case in range(16000):
            for address, size in regions:
                r.uc.mem_write(address, rng.randbytes(size))
            r.write(obj, "<4Q", buffers, cfg, nodes[4], nodes[5])
            phase = rng.randrange(4)
            r.write(
                obj + 0x20,
                "<h4B",
                rng.randrange(100),
                int(phase == 3),
                int(phase in (1, 2)),
                int(phase == 0 and case % 2),
                (
                    2
                    if phase == 2
                    else 1
                    if phase == 1 or phase == 0 and case % 2
                    else 0
                ),
            )
            r.write(
                obj + 0x28,
                "<If",
                rng.choice([1, 2, 4, 8, 3, 6, 9, 12]),
                rng.uniform(1, 50),
            )
            r.write(obj + 0x30, "<2i", rng.randrange(0, 2000), rng.randrange(0, 3000))
            r.write(
                obj + 0x5C, "<2i", rng.randrange(-200, 2200), rng.randrange(-200, 3200)
            )
            r.write(
                obj + 0xF8,
                "<4i",
                rng.randrange(0, 2000),
                rng.randrange(0, 3000),
                rng.randrange(-200, 2200),
                rng.randrange(-200, 3200),
            )
            r.write(
                obj + 0x108,
                "<3B",
                rng.randrange(256),
                rng.randrange(2),
                rng.randrange(2),
            )
            r.write(cfg + 4, "<5h", *(rng.randrange(100) for _ in range(5)))
            r.write(cfg + 0xE, "<6h", *(rng.randrange(50) for _ in range(6)))
            r.write(cfg + 0x1C, "<B", rng.randrange(2))
            r.write(bounds, "<4i", 0, 2000, 0, 3000)
            count = rng.randrange(4)
            for i, node in enumerate(nodes):
                r.write(
                    node, "<2i", rng.randrange(-250, 2250), rng.randrange(-250, 3250)
                )
                r.write(
                    node + 0x2C,
                    "<2i",
                    rng.randrange(-250, 2250),
                    rng.randrange(-250, 3250),
                )
                r.write(node + 0xA8, "<I", rng.randrange(6))
                r.write(node + 0x98, "<I", rng.randrange(3))
                r.write(
                    node + 0x18, "<Q", nodes[i + 1] if i + 1 < count or i == 6 else 0
                )
            r.write(buffers + 0xC80, "<Q", nodes[6] if case % 11 else 0)
            before = [bytes(r.uc.mem_read(a, n)) for a, n in regions]
            args = (obj, nodes[0] if count else 0, rng.randrange(5), bounds)
            expected_return = run_border(r, *args)
            expected = [bytes(r.uc.mem_read(a, n)) for a, n in regions]
            for (a, _), data in zip(regions, before):
                r.uc.mem_write(a, data)
            actual_return = r.call(0x5F73DC, *args)
            self.assertEqual(actual_return, expected_return, case)
            for (a, n), data in zip(regions, expected):
                actual = bytes(r.uc.mem_read(a, n))
                if actual != data:
                    self.fail(
                        (
                            case,
                            hex(a),
                            [
                                (hex(i), x, y)
                                for i, (x, y) in enumerate(zip(actual, data))
                                if x != y
                            ][:30],
                        )
                    )

import os
import random
import unittest


@unittest.skipUnless(
    os.environ.get("DUO2_STOCK_LIBRARY"), "private oracle not supplied"
)
class ReportManagerOracleTests(unittest.TestCase):
    def test_complete_output_flow(self):
        from stock_runtime import StockRuntime
        from reference_pen_report_manager_hook import run_report_manager

        r = StockRuntime(os.environ["DUO2_STOCK_LIBRARY"])
        obj, output, cfg, buffers = [r.alloc(n) for n in (0x60, 0x1D0, 0x90, 0xC88)]
        nodes = [r.alloc(0xC8) for _ in range(15)]
        regions = [(obj, 0x60), (output, 0x1D0), (cfg, 0x90), (buffers, 0xC88)] + [
            (n, 0xC8) for n in nodes
        ]
        rng = random.Random(2026110917)
        for case in range(8000):
            for address, size in regions:
                r.uc.mem_write(address, rng.randbytes(size))
            count = rng.randrange(15)
            pending = rng.randrange(count + 1)
            r.write(obj, "<Q", buffers)
            r.write(obj + 0x28, "<Q", cfg)
            r.write(obj + 0x20, "<H", rng.choice([0, 100, 500, 1000]))
            r.write(obj + 0x24, "<I", rng.randrange(2))
            r.write(obj + 0x30, "<H", rng.choice([0, 1, 98, 99, 100, 65535]))
            r.write(obj + 0x34, "<2i", 20000, 20000)
            r.write(obj + 0x50, "<2d", rng.uniform(0.1, 3), rng.uniform(0.1, 3))
            r.write(cfg + 0x28, "<2i", 1000, 1500)
            r.write(cfg + 0x88, "<B", rng.randrange(2))
            r.write(buffers + 0xC80, "<Q", nodes[-1])
            for i, node in enumerate(nodes):
                r.write(node + 0x18, "<Q", nodes[i + 1] if i + 1 < count else 0)
                r.write(
                    node, "<2i", rng.randrange(-500, 4000), rng.randrange(-500, 4000)
                )
                r.write(node + 0x94, "<2I", rng.randrange(4), rng.randrange(3))
                r.write(node + 0xA8, "<I", rng.randrange(6))
            # Suspension supplies a pending tail beginning at an unresolved report.
            pending = next(
                (i for i in range(count) if r.read(nodes[i] + 0x98, "<I")[0] == 2),
                count,
            )
            before = [bytes(r.uc.mem_read(a, n)) for a, n in regions]
            args = (
                obj,
                output,
                nodes[0] if count else 0,
                nodes[pending] if pending < count else 0,
                nodes[-1],
                rng.randrange(2),
            )
            run_report_manager(r, *args)
            expected = [bytes(r.uc.mem_read(a, n)) for a, n in regions]
            for (a, _), data in zip(regions, before):
                r.uc.mem_write(a, data)
            r.call(0x5ED408, *args)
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

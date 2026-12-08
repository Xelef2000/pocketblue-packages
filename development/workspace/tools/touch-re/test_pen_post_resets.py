import os
import random
import unittest


@unittest.skipUnless(
    os.environ.get("DUO2_STOCK_LIBRARY"), "private oracle not supplied"
)
class PostResetOracleTests(unittest.TestCase):
    def test_complete_memory(self):
        from stock_runtime import StockRuntime
        from reference_pen_post_resets_hook import run_post_reset

        r = StockRuntime(os.environ["DUO2_STOCK_LIBRARY"])
        obj, buffers = r.alloc(0x300), r.alloc(0xC90)
        nodes = [r.alloc(0xC8) for _ in range(16)]
        regions = [(obj, 0x300), (buffers, 0xC90)] + [(p, 0xC8) for p in nodes]
        rng = random.Random(2026110931)
        methods = (0x687AE8, 0x64BAF8, 0x65E884, 0x5F724C, 0x5F6FB4)
        for case in range(15000):
            method = methods[case % len(methods)]
            for a, n in regions:
                r.uc.mem_write(a, rng.randbytes(n))
            r.write(buffers + 0xC80, "<Q", nodes[-1])
            r.write(nodes[-1] + 0x18, "<Q", 0)
            if method in (0x64BAF8, 0x65E884):
                used = 0
                for offset, maximum in (
                    ((0x10, 4), (0x28, 5), (0x40, 3))
                    if method == 0x64BAF8
                    else ((8, 5), (0x20, 5))
                ):
                    count = rng.randrange(maximum + 1)
                    selected = nodes[used : used + count]
                    used += count
                    head = obj + offset
                    r.write(
                        head,
                        "<3Q",
                        selected[0] if count else head,
                        selected[-1] if count else head,
                        count,
                    )
                    for i, pointer in enumerate(selected):
                        r.write(
                            pointer,
                            "<2Q",
                            selected[i + 1] if i + 1 < count else head,
                            selected[i - 1] if i else head,
                        )
            elif method == 0x5F724C:
                r.write(obj, "<Q", buffers)
                r.write(obj + 0x10, "<2Q", nodes[0], nodes[1])
                r.write(obj + 0x25, "<B", rng.randrange(3))
            elif method == 0x5F6FB4:
                count = rng.randrange(10)
                r.write(
                    obj,
                    "<3Q",
                    buffers,
                    nodes[0] if count else 0,
                    nodes[count - 1] + 0x18 if count else obj + 8,
                )
                for i in range(count):
                    r.write(nodes[i] + 0x18, "<Q", nodes[i + 1] if i + 1 < count else 0)
            before = [bytes(r.uc.mem_read(a, n)) for a, n in regions]
            run_post_reset(r, method, obj)
            expected = [bytes(r.uc.mem_read(a, n)) for a, n in regions]
            for (a, n), data in zip(regions, before):
                r.uc.mem_write(a, data)
            r.call(method, obj, case % 2)
            for region, ((a, n), data) in enumerate(zip(regions, expected)):
                actual = bytes(r.uc.mem_read(a, n))
                self.assertEqual(
                    actual,
                    data,
                    (
                        case,
                        hex(method),
                        region,
                        [
                            (hex(i), x, y)
                            for i, (x, y) in enumerate(zip(actual, data))
                            if x != y
                        ][:20],
                    ),
                )

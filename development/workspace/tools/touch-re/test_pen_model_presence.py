import os
import random
import unittest


@unittest.skipUnless(
    os.environ.get("DUO2_STOCK_LIBRARY"), "private oracle not supplied"
)
class ModelPresenceTests(unittest.TestCase):
    def test_initialized_maps(self):
        from stock_runtime import StockRuntime
        from reference_pen_model_presence_hook import run_model_presence

        r = StockRuntime(os.environ["DUO2_STOCK_LIBRARY"])
        obj, source, tree, nodes = [r.alloc(n) for n in (0xD68, 0x408, 24, 64 * 24)]
        enabled = r.read(0xC2E3C0, "<Q")[0]
        regions = [
            (obj, 0xD68),
            (source, 0x408),
            (tree, 24),
            (nodes, 64 * 24),
            (enabled, 1),
        ]
        rng = random.Random(2026110947)
        for case in range(6000):
            for a, n in regions:
                r.uc.mem_write(a, rng.randbytes(n))
            r.write(obj + 0x28, "<Q", tree)
            cursor = 0

            def build(keys, parent, fmt):
                nonlocal cursor
                if not keys:
                    return 0, 0
                mid = len(keys) // 2
                node = nodes + cursor * 64
                cursor += 1
                left, smallest = build(keys[:mid], node, fmt)
                right, _ = build(keys[mid + 1 :], node, fmt)
                r.write(node, "<3Q", left, right, parent)
                r.write(node + 24, "<B", 1)
                r.write(node + 32, fmt, keys[mid])
                if fmt == "<i":
                    vendors = sorted(rng.sample(range(256), rng.randrange(4)))
                    inner, first = build(vendors, node + 0x30, "<B")
                    r.write(
                        node + 0x28, "<3Q", first or node + 0x30, inner, len(vendors)
                    )
                return node, smallest or node

            keys = [0] + ([4] if case % 3 else [])
            root, first = build(keys, tree + 8, "<i")
            r.write(tree, "<3Q", first, root, len(keys))
            r.write(enabled, "<B", case % 2)
            r.write(source + 0x2C8, "<B", rng.randrange(256))
            address = (0x666BA4, 0x66AF80)[case % 2]
            before = [bytes(r.uc.mem_read(a, n)) for a, n in regions]
            expected_return = run_model_presence(r, address, obj, source)
            expected = [bytes(r.uc.mem_read(a, n)) for a, n in regions]
            for (a, n), data in zip(regions, before):
                r.uc.mem_write(a, data)
            actual_return = r.call(address, obj, source)
            if address == 0x66AF80:
                self.assertEqual(actual_return, expected_return, case)
            for index, ((a, n), data) in enumerate(zip(regions, expected)):
                self.assertEqual(bytes(r.uc.mem_read(a, n)), data, (case, index))

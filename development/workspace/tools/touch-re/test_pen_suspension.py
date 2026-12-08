import os
import random
import unittest
from types import SimpleNamespace
from pen_suspension import SuspensionManager


class SuspensionTests(unittest.TestCase):
    def test_retained_tail_resolves_and_empty_input_preserves(self):
        a = SimpleNamespace(window=2, category=1)
        b = SimpleNamespace(window=2, category=1)
        c = SimpleNamespace(window=2, category=0)
        state = SuspensionManager()
        self.assertEqual(state.update([a]), ([], a))
        self.assertEqual(state.update([]), ([], None))
        self.assertEqual(state.pending, [a])
        self.assertEqual(state.update([b]), ([], b))
        self.assertEqual(state.update([c]), ([a, b, c], None))
        self.assertEqual([n.window for n in [a, b, c]], [1, 1, 1])
        self.assertEqual(state.pending, [])


@unittest.skipUnless(
    os.environ.get("DUO2_STOCK_LIBRARY"), "private oracle not supplied"
)
class SuspensionOracleTests(unittest.TestCase):
    def test_complete_memory_and_return(self):
        from stock_runtime import StockRuntime
        from reference_pen_suspension_hook import run_suspension

        r = StockRuntime(os.environ["DUO2_STOCK_LIBRARY"])
        obj, output = r.alloc(0x40), r.alloc(8)
        nodes = [r.alloc(0xC8) for _ in range(12)]
        regions = [(obj, 0x40), (output, 8)] + [(n, 0xC8) for n in nodes]
        rng = random.Random(2026110913)
        for case in range(6000):
            for address, size in regions:
                r.uc.mem_write(address, rng.randbytes(size))
            old_count = rng.randrange(6)
            new_count = rng.randrange(7)
            for i, node in enumerate(nodes):
                following = (
                    nodes[i + 1]
                    if i + 1 < old_count or old_count <= i < old_count + new_count - 1
                    else 0
                )
                r.write(node + 0x18, "<Q", following)
                r.write(node + 0x98, "<I", 2 if i < old_count else rng.randrange(5))
                r.write(
                    node + 0xA8,
                    "<I",
                    rng.randrange(1, 4) if i < old_count else rng.randrange(4),
                )
            r.write(
                obj + 8,
                "<2Q",
                nodes[0] if old_count else 0,
                nodes[old_count - 1] + 0x18 if old_count else obj + 8,
            )
            incoming = nodes[old_count] if new_count else 0
            before = [bytes(r.uc.mem_read(a, n)) for a, n in regions]
            expected_return = run_suspension(r, obj, incoming, output)
            expected = [bytes(r.uc.mem_read(a, n)) for a, n in regions]
            for (address, _), data in zip(regions, before):
                r.uc.mem_write(address, data)
            actual_return = r.call(0x5F7130, obj, incoming, output)
            self.assertEqual(actual_return, expected_return, case)
            for (address, size), data in zip(regions, expected):
                self.assertEqual(
                    bytes(r.uc.mem_read(address, size)), data, (case, hex(address))
                )

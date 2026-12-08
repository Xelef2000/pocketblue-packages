import os
import random
import struct
import unittest


@unittest.skipUnless(
    os.environ.get("DUO2_STOCK_LIBRARY"), "private oracle not supplied"
)
class InterpolationResetOracleTests(unittest.TestCase):
    def test_all_reset_events(self):
        from stock_runtime import StockRuntime
        from pen_interpolation_reset import PersistentInterpolation
        from pen_interpolation_flow import PenReport

        r = StockRuntime(os.environ["DUO2_STOCK_LIBRARY"])
        obj, manager = r.alloc(0x180), r.alloc(0xD00)
        nodes = [r.alloc(0xC0) for _ in range(5)]
        rng = random.Random(2026110905)
        for i in range(3000):
            r.uc.mem_write(obj, rng.randbytes(0x180))
            count = rng.randrange(5)
            r.write(
                obj + 8,
                "<3Q",
                manager,
                nodes[0] if count else 0,
                nodes[count - 1] + 0x18 if count else obj + 0x10,
            )
            r.write(manager + 0xC80, "<Q", nodes[-1])
            for j, ptr in enumerate(nodes):
                r.uc.mem_write(ptr, rng.randbytes(0xC0))
                r.write(ptr + 0x18, "<Q", nodes[j + 1] if j + 1 < count else 0)
            original = bytes(r.uc.mem_read(obj, 0x180))
            reports = [
                PenReport(bytes(r.uc.mem_read(ptr, 0xC0))) for ptr in nodes[:count]
            ]
            flow = PersistentInterpolation(
                original[:0x118], reports, None, (0, 0, 0, 0)
            )
            kind = i % 3
            full = i % 2
            if kind == 0:
                flow.reset_buffers()
            elif kind == 1:
                flow.reset_mode()
            else:
                flow.reset_angles(full)
            expected = bytearray(original)
            expected[0x20:0x118] = flow.data[0x20:]
            free_head = nodes[-1]
            expected_nodes = {ptr: bytearray(r.uc.mem_read(ptr, 0xC0)) for ptr in nodes}
            if kind == 0:
                struct.pack_into("<2Q", expected, 0x10, 0, obj + 0x10)
                for ptr in nodes[:count]:
                    struct.pack_into("<Q", expected_nodes[ptr], 0x18, free_head)
                    free_head = ptr
            r.call((0x5EACA4, 0x5EAC60, 0x5EC240)[kind], obj, full)
            self.assertEqual(bytes(r.uc.mem_read(obj, 0x180)), expected, (i, kind))
            self.assertEqual(r.read(manager + 0xC80, "<Q")[0], free_head, (i, kind))
            for ptr, data in expected_nodes.items():
                self.assertEqual(bytes(r.uc.mem_read(ptr, 0xC0)), data, (i, kind))

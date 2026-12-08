import os
import random
import unittest


@unittest.skipUnless(
    os.environ.get("DUO2_STOCK_LIBRARY"), "private oracle not supplied"
)
class RingCentroidsFlowTests(unittest.TestCase):
    def test_complete_memory(self):
        from stock_runtime import StockRuntime
        from reference_pen_ring_centroids_flow_hook import run_ring_centroids_flow

        r = StockRuntime(os.environ["DUO2_STOCK_LIBRARY"])
        obj = r.alloc(0xD70)
        other = r.alloc(4)
        rng = random.Random(2026110967)
        for case in range(18000):
            r.uc.mem_write(obj, rng.randbytes(0xD70))
            r.write(obj + 0xD4, "<4B", 10, 50, 10, 50)
            r.write(other, "<4B", *(rng.randrange(7, 54) for _ in range(4)))
            for off in (0x120, 0x1B0):
                r.write(
                    obj + off,
                    "<18I",
                    *(
                        rng.randrange(0x100000000) if case % 7 else 42
                        for _ in range(18)
                    ),
                )
            args = (
                obj,
                obj + 0xA10,
                obj + 0x120,
                obj + 0xAA0,
                obj + 0x1B0,
                obj + 0x9E0,
                obj + 0x26E,
                obj + 0x26A,
                obj + 0x268,
                obj + 0x26C,
                other,
                other + 2,
                rng.randrange(2),
                rng.randrange(2),
            )
            before = bytes(r.uc.mem_read(obj, 0xD70))
            run_ring_centroids_flow(r, *args)
            expected = bytes(r.uc.mem_read(obj, 0xD70))
            r.uc.mem_write(obj, before)
            r.write(0x50FF000, "<6Q", *args[8:])
            r.call(0x66D0CC, *args[:8])
            actual = bytes(r.uc.mem_read(obj, 0xD70))
            self.assertEqual(
                actual,
                expected,
                (
                    case,
                    [
                        (hex(i), x, y)
                        for i, (x, y) in enumerate(zip(actual, expected))
                        if x != y
                    ][:16],
                ),
            )

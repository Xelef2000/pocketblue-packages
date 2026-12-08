import os
import random
import unittest


@unittest.skipUnless(
    os.environ.get("DUO2_STOCK_LIBRARY"), "private oracle not supplied"
)
class RingCentroidTests(unittest.TestCase):
    def test_complete_memory(self):
        from stock_runtime import StockRuntime
        from reference_pen_ring_centroid_hook import run_ring_centroid

        r = StockRuntime(os.environ["DUO2_STOCK_LIBRARY"])
        obj = r.alloc(0xD70)
        rng = random.Random(2026110959)
        for case in range(24000):
            r.uc.mem_write(obj, rng.randbytes(0xD70))
            axis = rng.randrange(2)
            delta = rng.randrange(-8, 9)
            low, high = rng.randrange(30), rng.randrange(30, 128)
            peak = (
                rng.choice(
                    [
                        low - delta,
                        high - delta,
                        low + 1 - delta,
                        high - 1 - delta,
                        rng.randrange(256),
                    ]
                )
                & 255
            )
            r.write(obj + 0x26C + axis, "<b", delta)
            r.write(obj + 0xD4 + axis * 2, "<2B", low, high)
            r.write(
                obj + 0xA10 + axis * 0x48,
                "<9d",
                *(rng.uniform(-65536, 65536) if case % 7 else 42.0 for _ in range(9)),
            )
            before = bytes(r.uc.mem_read(obj, 0xD70))
            run_ring_centroid(r, obj, axis, peak)
            expected = bytes(r.uc.mem_read(obj, 0xD70))
            r.uc.mem_write(obj, before)
            r.call(0x674244, obj, axis, peak)
            actual = bytes(r.uc.mem_read(obj, 0xD70))
            self.assertEqual(
                actual,
                expected,
                (
                    case,
                    axis,
                    delta,
                    peak,
                    [
                        (hex(i), x, y)
                        for i, (x, y) in enumerate(zip(actual, expected))
                        if x != y
                    ],
                ),
            )

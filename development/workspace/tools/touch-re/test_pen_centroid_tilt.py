import os
import random
import struct
import unittest


@unittest.skipUnless(
    os.environ.get("DUO2_STOCK_LIBRARY"), "private oracle not supplied"
)
class CentroidTiltTests(unittest.TestCase):
    def test_complete_memory(self):
        from stock_runtime import StockRuntime
        from reference_pen_centroid_tilt_hook import run_centroid_tilt
        from unicorn import arm64_const as arm

        r = StockRuntime(os.environ["DUO2_STOCK_LIBRARY"])
        sizes = (0xD70, 0x128, 2, 0x500, 0x100)
        addresses = [r.alloc(n) for n in sizes]
        obj, out, peaks, cfg, geometry = addresses
        rng = random.Random(2026110961)
        for case in range(18000):
            for a, n in zip(addresses, sizes):
                r.uc.mem_write(a, rng.randbytes(n))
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
            run_centroid_tilt(r, obj, out, peaks, *xy)
            expected = [bytes(r.uc.mem_read(a, n)) for a, n in zip(addresses, sizes)]
            for a, data in zip(addresses, before):
                r.uc.mem_write(a, data)
            for reg, value in zip((arm.UC_ARM64_REG_D0, arm.UC_ARM64_REG_D1), xy):
                r.uc.reg_write(reg, struct.unpack("<Q", struct.pack("<d", value))[0])
            r.call(0x680458, obj, out, peaks)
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

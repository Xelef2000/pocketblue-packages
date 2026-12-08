import os
import random
import struct
import unittest


@unittest.skipUnless(
    os.environ.get("DUO2_STOCK_LIBRARY"), "private oracle not supplied"
)
class DistanceOracleTests(unittest.TestCase):
    def test_continuous_complete_memory(self):
        from stock_runtime import StockRuntime
        from reference_pen_z_distance_hook import run_distance
        from unicorn import arm64_const as arm

        r = StockRuntime(os.environ["DUO2_STOCK_LIBRARY"])
        obj, cfg, history, output = [r.alloc(n) for n in (0x1F0, 0x40, 0x200, 0x46)]
        regions = [(obj, 0x1F0), (cfg, 0x40), (history, 0x200), (output, 0x46)]
        rng = random.Random(2026110923)
        for case in range(16000):
            if case % 307 == 0:
                for address, length in regions:
                    r.uc.mem_write(address, bytes(length))
                r.write(obj, "<2Q", cfg, history)
                r.write(cfg, "<6f", 100, 200, 50, 100, 800, 400)
                r.write(history + 0x2C + 0x1B, "<B", rng.randrange(8))
                r.call(0x64F2F4, obj)
                r.call(0x64F318, obj)
            r.uc.mem_write(output, rng.randbytes(0x46))
            valid, mode, physical = (
                case % 13 != 0,
                rng.choice([0, 1, 2, 5]),
                case % 17 != 0,
            )
            value = struct.unpack("<f", struct.pack("<f", rng.uniform(-50, 1300)))[0]
            before = [bytes(r.uc.mem_read(a, n)) for a, n in regions]
            run_distance(r, obj, valid, mode, physical, output, value)
            expected = [bytes(r.uc.mem_read(a, n)) for a, n in regions]
            for (address, size), data in zip(regions, before):
                r.uc.mem_write(address, data)
            r.uc.reg_write(
                arm.UC_ARM64_REG_S0, struct.unpack("<I", struct.pack("<f", value))[0]
            )
            r.call(0x64F728, obj, int(valid), mode, int(physical), output)
            for (address, size), data in zip(regions, expected):
                actual = bytes(r.uc.mem_read(address, size))
                self.assertEqual(
                    actual,
                    data,
                    (
                        case,
                        hex(address),
                        [
                            (hex(i), a, b)
                            for i, (a, b) in enumerate(zip(actual, data))
                            if a != b
                        ][:20],
                    ),
                )

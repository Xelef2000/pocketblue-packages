import os
import random
import struct
import unittest


@unittest.skipUnless(
    os.environ.get("DUO2_STOCK_LIBRARY"), "private oracle not supplied"
)
class AntConvertTests(unittest.TestCase):
    def test_complete_memory(self):
        from stock_runtime import StockRuntime
        from reference_pen_ant_convert_hook import run_ant_convert
        from unicorn import arm64_const as arm

        r = StockRuntime(os.environ["DUO2_STOCK_LIBRARY"])
        sizes = (0xD68, 0x70, 24, 2, 1)
        addresses = [r.alloc(n) for n in sizes]
        rng = random.Random(2026110945)
        for case in range(24000):
            for a, n in zip(addresses, sizes):
                r.uc.mem_write(a, rng.randbytes(n))
            obj, cfg, table, enabled, flag = addresses
            r.write(obj + 0x108, "<Q", cfg)
            r.write(obj + 0x248, "<Q", table)
            r.write(obj + 0x258, "<Q", enabled)
            r.write(obj + 0x240, "<I", case % 4)
            r.write(enabled, "<2B", rng.randrange(2), rng.randrange(2))
            for axis in range(2):
                r.write(
                    cfg + 0x60 + 4 * axis,
                    "<f",
                    rng.choice([0.0, 1.0, 32.5, -15.0, rng.random() * 1000]),
                )
                r.write(
                    cfg + 0x18 + 4 * axis,
                    "<I",
                    rng.choice([0, 1000, 2**32 - 1, rng.randrange(2**32)]),
                )
            value = rng.choice(
                [
                    float("nan"),
                    float("inf"),
                    -float("inf"),
                    0.0,
                    0.5,
                    rng.uniform(-500, 500),
                ]
            )
            axis, bypass, peak = rng.randrange(2), rng.randrange(4), rng.randrange(256)
            before = [bytes(r.uc.mem_read(a, n)) for a, n in zip(addresses, sizes)]
            expected_return = run_ant_convert(r, obj, axis, bypass, flag, peak, value)
            expected = [bytes(r.uc.mem_read(a, n)) for a, n in zip(addresses, sizes)]
            for a, data in zip(addresses, before):
                r.uc.mem_write(a, data)
            r.uc.reg_write(
                arm.UC_ARM64_REG_D0, struct.unpack("<Q", struct.pack("<d", value))[0]
            )
            actual_return = r.call(0x668114, obj, axis, bypass, flag, peak)
            self.assertEqual(actual_return, expected_return, case)
            for index, (a, n, data) in enumerate(zip(addresses, sizes, expected)):
                self.assertEqual(bytes(r.uc.mem_read(a, n)), data, (case, index))

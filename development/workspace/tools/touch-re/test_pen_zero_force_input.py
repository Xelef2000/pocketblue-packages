import os
import random
import unittest


@unittest.skipUnless(
    os.environ.get("DUO2_STOCK_LIBRARY"), "private oracle not supplied"
)
class ZeroInputOracleTests(unittest.TestCase):
    def test_prepared_input_bytes(self):
        from stock_runtime import StockRuntime
        from pen_zero_force_input import prepare_zero_force
        from unicorn import UC_HOOK_CODE, arm64_const as arm

        r = StockRuntime(os.environ["DUO2_STOCK_LIBRARY"])
        obj, source, output = r.alloc(0x1708), r.alloc(0x14C), r.alloc(0x1D0)
        pressure = r.symbol("g_IsPenPressureEnabled")
        observed = []

        def capture(uc, address, size, unused):
            observed.append(
                (
                    uc.reg_read(arm.UC_ARM64_REG_X0),
                    bytes(uc.mem_read(uc.reg_read(arm.UC_ARM64_REG_X1), 0x28)),
                    uc.reg_read(arm.UC_ARM64_REG_X2),
                )
            )
            uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

        r.uc.hook_add(UC_HOOK_CODE, capture, begin=0x64C91C, end=0x64C91C)
        rng = random.Random(2026110933)
        for case in range(12000):
            data = rng.randbytes(0x14C)
            enabled = case % 2
            r.uc.mem_write(source, data)
            r.write(pressure, "<B", enabled)
            r.call(0x5F2CA4, obj, source, output)
            self.assertEqual(
                observed.pop(),
                (obj + 0xCB8, prepare_zero_force(data, enabled), output + 0x140),
                case,
            )

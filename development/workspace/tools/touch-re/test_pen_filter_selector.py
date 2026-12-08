import os
import random
import struct
import unittest
from pen_filter_selector import FilterSelector


class SelectorTests(unittest.TestCase):
    def test_reversing_transition(self):
        s = FilterSelector()
        events = []
        kw = dict(
            iir=lambda: (0.0, 0.0),
            kalman=lambda: (100.0, 100.0),
            initialize_kalman=lambda: events.append("init"),
        )
        self.assertEqual(s.update(0, 1, (0, 0), (0.0, 0.0), 0, **kw), (0.0, 0.0))
        self.assertEqual(s.update(1, 2, (0, 0), (0.0, 0.0), 0, **kw), (0.0, 0.0))
        self.assertEqual(s.remaining, 9)
        self.assertEqual(s.update(2, 1, (0, 0), (0.0, 0.0), 0, **kw), (0.0, 0.0))
        self.assertEqual(s.remaining, 0)
        self.assertEqual(events, ["init"])


@unittest.skipUnless(
    os.environ.get("DUO2_STOCK_LIBRARY"), "private stock library not supplied"
)
class StockSelectorTests(unittest.TestCase):
    def test_control_flow_with_stubbed_filter_results(self):
        # The control-flow oracle is stock. Child filters are deliberately stubbed,
        # so this checks selection/blending only, not the Kalman algorithm itself.
        from stock_runtime import StockRuntime
        from unicorn import UC_HOOK_CODE, arm64_const as arm

        r = StockRuntime(os.environ["DUO2_STOCK_LIBRARY"])
        smoother, report, speeds_ptr, result, output = (
            r.alloc(n) for n in (0x400, 0x100, 0x100, 0x100, 16)
        )
        r.write(smoother + 0x10, "<Q", speeds_ptr)
        calls = []
        values = {"iir": (0.0, 0.0), "kalman": (0.0, 0.0)}

        def stub(name):
            def run(uc, address, size, unused):
                calls.append(name)
                if name != "init":
                    r.write(uc.reg_read(arm.UC_ARM64_REG_X8), "<dd", *values[name])
                uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

            return run

        for address, name in (
            (0x649AA4, "init"),
            (0x64ADF0, "iir"),
            (0x64AB04, "kalman"),
        ):
            r.uc.hook_add(UC_HOOK_CODE, stub(name), begin=address, end=address)
        s = FilterSelector()
        rng = random.Random(31013)
        expected_calls = []

        def reference(name):
            expected_calls.append(name)
            return values.get(name)

        for i in range(6000):
            before, after = rng.randrange(6), rng.randrange(6)
            regions = tuple(rng.randrange(6) for _ in range(2))
            speeds = tuple(rng.choice((0.0, 100.0, 101.0, 500.0)) for _ in range(2))
            mode = rng.randrange(3)
            values.update(
                {k: tuple(rng.uniform(-20000, 20000) for _ in range(2)) for k in values}
            )
            r.write(smoother + 0xA4, "<I", before)
            r.write(report + 0xA8, "<I", after)
            r.write(report + 0x8C, "<ii", *regions)
            r.write(report + 0xC0, "<I", mode)
            r.write(speeds_ptr + 0x50, "<ff", *speeds)
            calls.clear()
            expected_calls.clear()
            r.uc.reg_write(arm.UC_ARM64_REG_X8, output)
            r.call(0x64B1A4, smoother, report, result)
            expected = s.update(
                before,
                after,
                regions,
                speeds,
                mode,
                iir=lambda: reference("iir"),
                kalman=lambda: reference("kalman"),
                initialize_kalman=lambda: reference("init"),
            )
            self.assertEqual(
                bytes(r.uc.mem_read(output, 16)), struct.pack("<dd", *expected), i
            )
            self.assertEqual(r.read(smoother + 0x204, "<II"), (s.mode, s.remaining), i)
            self.assertEqual(calls, expected_calls, i)

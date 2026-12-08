import os
import random
import unittest


@unittest.skipUnless(
    os.environ.get("DUO2_STOCK_LIBRARY"), "private oracle not supplied"
)
class PressureEntryOracleTests(unittest.TestCase):
    def test_continuous_history_and_expiry(self):
        from stock_runtime import StockRuntime
        from pen_pressure_entry import PressureEntryHistory

        r = StockRuntime(os.environ["DUO2_STOCK_LIBRARY"])
        obj, output = r.alloc(0x50), r.alloc(2)
        rng = random.Random(2026110921)
        model = PressureEntryHistory(rng.randbytes(0x50))
        r.uc.mem_write(obj, bytes(model.data))
        cycle = 0
        for case in range(20000):
            if case % 71 == 0:
                model.reset()
                r.call(0x64EF88, obj)
                cycle = rng.choice([0, 0xFFFFFF00])
            elif case % 7 in (0, 1):
                cycle = (cycle + rng.randrange(1000)) & 0xFFFFFFFF
                valid, pressure = model.output(cycle)
                result = r.call(0x64F0E4, obj, cycle, output)
                self.assertEqual(
                    (bool(result & 1), r.read(output, "<H")[0]), (valid, pressure), case
                )
            elif case % 7 == 2:
                model.remove_old(cycle)
                r.call(0x64F1E0, obj, cycle)
            elif case % 7 == 3:
                model.average()
                r.call(0x64F08C, obj)
            else:
                pressure = rng.randrange(65536)
                cycle = (cycle + rng.randrange(100)) & 0xFFFFFFFF
                model.add(pressure, cycle)
                r.call(0x64EFA0, obj, pressure, cycle)
            self.assertEqual(bytes(model.data), bytes(r.uc.mem_read(obj, 0x50)), case)

import math
import os
import random
import unittest
from pen_position_kalman import PositionKalman


class KalmanTests(unittest.TestCase):
    def test_stationary_and_counter_wrap(self):
        k = PositionKalman()
        self.assertEqual(k.update((100, 200), 255, 1.0), ((100.0, 200.0), None))
        self.assertEqual(k.update((100, 200), 0, 1.0)[0], (100.0, 200.0))
        with self.assertRaises(ValueError):
            k.update((100, 200), 0, 1.0)


@unittest.skipUnless(
    os.environ.get("DUO2_STOCK_LIBRARY"), "private stock library not supplied"
)
class StockKalmanTests(unittest.TestCase):
    def test_differential_full_position_kalman(self):
        from stock_runtime import StockRuntime
        from unicorn import arm64_const as arm

        r = StockRuntime(os.environ["DUO2_STOCK_LIBRARY"])
        smoother, report, output, auxiliary = (
            r.alloc(n) for n in (0x400, 0x100, 16, 0x100)
        )
        r.call(0x649AA4, smoother)
        k = PositionKalman()
        rng = random.Random(31015)
        counter = 0
        for i in range(1500):
            xy = (
                int(12000 + 4000 * math.sin(i * 0.031)),
                int(8000 + 3000 * math.cos(i * 0.047)),
            )
            counter = (counter + rng.randrange(1, 6)) & 255
            measurement = rng.choice((0.0, 0.49, 0.5, 0.51, 1.0, 2.0))
            r.write(report, "<iiB", *xy, counter)
            r.write(report + 12, "<f", measurement)
            r.uc.reg_write(arm.UC_ARM64_REG_X8, output)
            r.call(0x64AB04, smoother, report, auxiliary)
            expected, speed = k.update(xy, counter, measurement)
            actual = r.read(output, "<dd")
            for a, b in zip(actual, expected):
                self.assertAlmostEqual(a, b, delta=1e-8, msg=str(i))
            self.assertEqual(r.read(smoother + 0x1D4, "<f")[0], k.measurement, i)
            self.assertEqual(r.read(smoother + 0x1D8, "<d")[0], k.speed, i)
            if speed is not None:
                self.assertEqual(r.read(auxiliary + 0x19, "<dB"), (speed, 1), i)
            ptr, rows, cols = r.read(smoother + 0xC0 + 0x60, "<QQQ")
            self.assertEqual((rows, cols), (4, 4))
            actual_covariance = r.read(ptr, "<16d")
            for j, value in enumerate(actual_covariance):
                self.assertAlmostEqual(
                    value, k.covariance[j % 4][j // 4], delta=1e-12, msg=str(i)
                )

import os
import random
import struct
import unittest
from pen_kalman_noise import measurement_noise, process_noise


class NoiseTests(unittest.TestCase):
    def test_measurement_floor_and_ceiling(self):
        self.assertEqual(measurement_noise(0, 0), (0.0, 32.20000076293945))
        self.assertEqual(measurement_noise(2, 2), (2.0, 0.20000000298023224))

    def test_counter_wrap_and_zero_rejection(self):
        self.assertEqual(process_noise(0, (0, 0), (3, 4), 255, 0)[1], 5.0)
        with self.assertRaises(ValueError):
            process_noise(0, (0, 0), (3, 4), 1, 1)


@unittest.skipUnless(
    os.environ.get("DUO2_STOCK_LIBRARY"), "private stock library not supplied"
)
class StockNoiseTests(unittest.TestCase):
    def test_differential_noise_controls(self):
        from stock_runtime import StockRuntime
        from unicorn import UC_HOOK_CODE, arm64_const as arm

        r = StockRuntime(os.environ["DUO2_STOCK_LIBRARY"])
        smoother, report, xy, output = (r.alloc(n) for n in (0x400, 0x100, 16, 0x100))
        observed = []

        def intercept(uc, address, size, unused):
            observed.append(uc.reg_read(arm.UC_ARM64_REG_D0))
            uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

        for a in (0x651008, 0x6510D8):
            r.uc.hook_add(UC_HOOK_CODE, intercept, begin=a, end=a)
        rng = random.Random(31014)
        filtered_measurement = filtered_speed = 0.0
        for i in range(6000):
            value = rng.choice((0.0, 0.49, 0.5, 0.51, 1.0, 2.0, rng.random() * 4))
            r.write(smoother + 0x1D4, "<f", filtered_measurement)
            r.write(report + 12, "<f", value)
            r.call(0x64AA84, smoother, report)
            filtered_measurement, noise = measurement_noise(filtered_measurement, value)
            self.assertEqual(r.read(smoother + 0x1D4, "<f")[0], filtered_measurement, i)
            self.assertEqual(
                observed.pop(), struct.unpack("<Q", struct.pack("<d", noise))[0], i
            )
            before = tuple(rng.randrange(-20000, 20000) for _ in range(2))
            after = tuple(v + rng.randrange(-1500, 1500) for v in before)
            counter = rng.randrange(256)
            next_counter = (counter + rng.randrange(1, 256)) & 255
            r.write(smoother + 0x1D8, "<d", filtered_speed)
            r.write(smoother + 0x1F0, "<dd", *before)
            r.write(smoother + 0x1E0, "<B", counter)
            r.write(report + 8, "<B", next_counter)
            r.write(xy, "<dd", *after)
            r.call(0x64A9C4, smoother, report, xy, output)
            filtered_speed, speed, noise = process_noise(
                filtered_speed, before, after, counter, next_counter
            )
            self.assertEqual(r.read(smoother + 0x1D8, "<d")[0], filtered_speed, i)
            self.assertEqual(r.read(output + 0x19, "<dB"), (speed, 1), i)
            self.assertEqual(
                observed.pop(), struct.unpack("<Q", struct.pack("<d", noise))[0], i
            )

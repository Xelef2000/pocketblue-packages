import os
import random
import struct
import unittest


@unittest.skipUnless(
    os.environ.get("DUO2_STOCK_LIBRARY"), "private oracle not supplied"
)
class SpeedOracleTests(unittest.TestCase):
    def test_continuous_state_and_output(self):
        from stock_runtime import StockRuntime
        from reference_pen_speed_hook import load_speed, run_speed, PROFILE

        r = StockRuntime(os.environ["DUO2_STOCK_LIBRARY"])
        native, owned, source, out_native, out_owned = [
            r.alloc(n) for n in (0x98, 0x98, 0xC0, 2, 2)
        ]
        for obj in (native, owned):
            for offset in (8, 0x20):
                r.write(obj + offset, "<3Q", obj + offset, obj + offset, 0)
            r.write(obj, "<B", 1)
        values = dict(
            noise_a=0.05,
            noise_b=0.2,
            min_time=0.5,
            max_time=100.0,
            position_noise=2.0,
            min_position_noise=1.0,
            hysteresis=0.8,
            max_speed=50.0,
            inverse_max=0.02,
            data_count=16,
            speed_count=5,
        )
        for name, value in values.items():
            r.write(
                r.symbol("_ZN25PenSpeedEstimationManager" + PROFILE[name]),
                "<Q" if name.endswith("_count") else "<f",
                value,
            )
        weights = r.alloc(20)
        r.write(weights, "<5f", 1.0, 0.7, 0.5, 0.3, 0.1)
        r.write(
            r.symbol("_ZN25PenSpeedEstimationManager20mSpeedHistoryWeightsE"),
            "<Q",
            weights,
        )
        rng = random.Random(2026110918)
        timestamp = 16777000
        for case in range(10000):
            r.uc.mem_write(source, rng.randbytes(0xC0))
            r.write(source + 4, "<B", rng.choice([1, 1, 2, 2, 3]))
            r.write(source + 0x10, "<I", rng.choice([0, 1, 2, 5, 6, 7]))
            r.write(source + 0x20, "<I", rng.randrange(3))
            r.write(
                source + 0x28, "<I", 0 if case % 127 == 0 else rng.choice([2, 2, 2, 3])
            )
            r.write(source + 0x34, "<B", int(case % 131 == 0))
            r.write(source + 0x40, "<2f", rng.uniform(0.1, 20), rng.uniform(0.1, 20))
            timestamp = (timestamp + rng.randrange(1, 40)) & 0xFFFFFF
            r.write(source + 0x50, "<I", timestamp)
            r.write(
                source + 0x5C,
                "<2i",
                rng.randrange(-10000, 10000),
                rng.randrange(-10000, 10000),
            )
            r.write(source + 0xBC, "<f", 0.001)
            r.call(0x65F0F4, native, source, out_native)
            run_speed(r, owned, source, out_owned)
            self.assertEqual(
                bytes(r.uc.mem_read(out_native, 2)),
                bytes(r.uc.mem_read(out_owned, 2)),
                case,
            )
            a, _, _ = load_speed(r, native)
            b, _, _ = load_speed(r, owned)
            for begin, end in ((0x38, 0x40), (0x70, 0x98)):
                self.assertEqual(
                    a.data[begin:end], b.data[begin:end], (case, hex(begin))
                )
            for name, fmt in (
                ("history", "<2i2fi"),
                ("speeds", "<f"),
                ("times", "<f"),
                ("features", "<4f"),
            ):

                def encoded(state):
                    return [
                        struct.pack(
                            fmt, *(value if isinstance(value, tuple) else (value,))
                        )
                        for value in getattr(state, name)
                    ]

                self.assertEqual(encoded(a), encoded(b), (case, name))

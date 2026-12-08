import os
import random
import unittest


@unittest.skipUnless(
    os.environ.get("DUO2_STOCK_LIBRARY"), "private oracle not supplied"
)
class ZeroForceOracleTests(unittest.TestCase):
    def test_continuous_state_reports_histories(self):
        from stock_runtime import StockRuntime
        from reference_pen_zero_force_hook import run_zero_force, histories

        r = StockRuntime(os.environ["DUO2_STOCK_LIBRARY"])
        obj, cfg, history, curve, source, output, distance_cfg = [
            r.alloc(n) for n in (0x2F8, 0x200, 0x200, 0x40, 0x28, 0x4D, 0x18)
        ]
        regions = [
            (obj, 0x2F8),
            (cfg, 0x200),
            (history, 0x200),
            (curve, 0x40),
            (source, 0x28),
            (output, 0x4D),
            (distance_cfg, 0x18),
        ]
        rng = random.Random(2026110924)
        for case in range(16000):
            if case % 701 == 0:
                for a, n in regions:
                    r.uc.mem_write(a, bytes(n))
                r.write(obj, "<2Q", curve, cfg)
                for offset in (0x10, 0x28, 0x40):
                    r.write(obj + offset, "<3Q", obj + offset, obj + offset, 0)
                r.write(obj + 0x100, "<2Q", distance_cfg, history)
                r.write(distance_cfg, "<6f", 100, 200, 50, 100, 800, 400)
                r.write(cfg + 0x28, "<B", 1)
                r.write(obj + 0x6C, "<2f", 0.99, 20.0)
                r.write(obj + 0xE8, "<3f", 1.0, 0.5, 2.0)
                r.call(0x64EF88, obj + 0x98)
                r.call(0x64F2F4, obj + 0x100)
                r.call(0x64F318, obj + 0x100)
            # Long physical and low-distance runs exercise voltage and ZFI transitions.
            phase = case % 701
            contact = 1 if phase < 400 else rng.randrange(3)
            pressure = (
                rng.randrange(500, 3000)
                if phase < 400
                else rng.choice([0, 0, 0, 65535, 100, 900])
            )
            distance = rng.uniform(-10, 10) if phase > 400 else rng.uniform(0, 80)
            r.write(source, "<B", int(case % 17 != 0))
            r.write(source + 4, "<fB", distance, int(case % 23 != 0))
            r.write(source + 12, "<f", rng.uniform(10, 30))
            r.write(
                source + 0x18,
                "<IHB",
                contact,
                pressure,
                5 if case % 11 else rng.randrange(8),
            )
            r.write(
                source + 0x20,
                "<HI",
                rng.choice([0, 4499, 9000, 65535, rng.randrange(10000)]),
                0,
            )
            r.write(source + 0x24, "<I", case)
            before = [bytes(r.uc.mem_read(a, n)) for a, n in regions]
            old_lists = histories(r, obj)
            old_nodes = [
                (p, bytes(r.uc.mem_read(p, 0x18)))
                for nodes, values in old_lists
                for p in nodes
            ]
            run_zero_force(r, obj, source, output)
            expected = [bytes(r.uc.mem_read(a, n)) for a, n in regions]
            expected_lists = [v for nodes, v in histories(r, obj)]
            for (a, n), data in zip(regions, before):
                r.uc.mem_write(a, data)
            for a, data in old_nodes:
                r.uc.mem_write(a, data)
            r.call(0x64C91C, obj, source, output)
            for region, ((a, n), data) in enumerate(zip(regions, expected)):
                actual = bytearray(r.uc.mem_read(a, n))
                data = bytearray(data)
                if region == 0:
                    for offset in (0x10, 0x28, 0x40):
                        actual[offset : offset + 16] = data[offset : offset + 16] = (
                            bytes(16)
                        )
                self.assertEqual(
                    actual,
                    data,
                    (
                        case,
                        region,
                        [
                            (hex(i), x, y)
                            for i, (x, y) in enumerate(zip(actual, data))
                            if x != y
                        ][:20],
                    ),
                )
            self.assertEqual(
                [v for nodes, v in histories(r, obj)], expected_lists, case
            )

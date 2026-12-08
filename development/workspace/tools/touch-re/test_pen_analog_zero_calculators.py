import os, random, unittest, struct


@unittest.skipUnless(
    os.environ.get("DUO2_STOCK_LIBRARY"), "private oracle not supplied"
)
class CalculatorTests(unittest.TestCase):
    def test_complete_memory_and_returns(self):
        from stock_runtime import StockRuntime
        from unicorn import arm64_const as arm
        from reference_pen_analog_zero_calculators_hook import (
            voltage,
            proximity,
            distance,
        )

        r = StockRuntime(os.environ["DUO2_STOCK_LIBRARY"])
        rng = random.Random(2026110973)
        signals, offsets, cfg, out = [r.alloc(n) for n in (0x90, 8, 0x10B0, 8)]
        last = r.read(0xC2E978, "<Q")[0]
        history = r.read(0xC2E980, "<Q")[0]
        spans = [
            (signals, 0x90),
            (offsets, 8),
            (cfg, 0x10B0),
            (out, 8),
            (last, 4),
            (history, 16),
        ]
        bits = lambda x: struct.pack("<f", x)
        for case in range(2400):
            r.write(signals, "<36f", *[rng.uniform(0, 4) for _ in range(36)])
            r.write(offsets, "<2i", rng.randrange(-3, 4), rng.randrange(-3, 4))
            r.write(cfg, "<1068f", *[rng.uniform(-0.2, 0.2) for _ in range(1068)])
            r.write(out, "<Q", rng.getrandbits(64))
            r.write(history, "<4f", *[rng.uniform(-1, 1) for _ in range(4)])
            cycle = rng.getrandbits(32)
            r.write(last, "<I", (cycle - rng.randrange(16)) & 0xFFFFFFFF)
            address = (0x6947EC, 0x6938D0, 0x6949E8)[case % 3]
            vol = rng.uniform(0.5, 2)
            valid = rng.randrange(2)
            if address == 0x6949E8:
                r.write(cfg, "<2f", rng.choice([0.0, 1000.0]), rng.uniform(0, 20))
            network = cfg + (8 if address == 0x6949E8 else 0)
            r.write(network + 0x1094, "<f", rng.uniform(0.5, 2))
            before = [bytes(r.uc.mem_read(p, n)) for p, n in spans]
            if address == 0x6947EC:
                expected_float = voltage(r, signals, offsets, cfg)
                args = (0, signals, offsets, cfg)
            elif address == 0x6938D0:
                expected_float = proximity(r, r.read(signals, "<14f"), cfg)
                args = (signals, cfg)
            else:
                expected_return = distance(
                    r,
                    signals,
                    offsets,
                    cfg,
                    struct.unpack("<f", bits(vol))[0],
                    valid,
                    cycle,
                    out,
                )
                args = (signals, offsets, cfg, valid, cycle, out)
            expected = [bytes(r.uc.mem_read(p, n)) for p, n in spans]
            for (p, n), data in zip(spans, before):
                r.uc.mem_write(p, data)
            r.uc.reg_write(arm.UC_ARM64_REG_S0, int.from_bytes(bits(vol), "little"))
            returned = r.call(address, *args)
            if address == 0x6949E8:
                self.assertEqual(returned, expected_return, case)
            else:
                self.assertEqual(
                    r.uc.reg_read(arm.UC_ARM64_REG_S0).to_bytes(4, "little"),
                    bits(expected_float),
                    (case, hex(address)),
                )
            for index, ((p, n), data) in enumerate(zip(spans, expected)):
                actual = bytes(r.uc.mem_read(p, n))
                self.assertEqual(
                    actual,
                    data,
                    (
                        case,
                        index,
                        hex(address),
                        [
                            (hex(i), a, b)
                            for i, (a, b) in enumerate(zip(actual, data))
                            if a != b
                        ][:16],
                    ),
                )

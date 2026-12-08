import os, random, unittest


@unittest.skipUnless(
    os.environ.get("DUO2_STOCK_LIBRARY"), "private oracle not supplied"
)
class ZeroSignalTests(unittest.TestCase):
    def test_complete_memory(self):
        from stock_runtime import StockRuntime
        from reference_pen_analog_zero_signals_hook import run_zero_signals

        r = StockRuntime(os.environ["DUO2_STOCK_LIBRARY"])
        obj, source, buffer, enabled, cfg = [
            r.alloc(n) for n in (0xB8, 0xB8, 0x200, 8, 0x7100)
        ]
        db = r.read(0xC2E238, "<Q")[0]
        rng = random.Random(2026110971)
        r.write(cfg, "<I", 5)
        for vendor in range(5):
            for axis in range(2):
                for ring in range(2):
                    for row in range(4):
                        r.write(
                            cfg
                            + vendor * 0x1658
                            + axis * 0xB0
                            + (0x14FC if ring else 0x1390)
                            + row * 0x2C,
                            "<11f",
                            *[rng.uniform(-1, 1) for _ in range(11)],
                        )
        for vendor in range(62):
            r.write(
                cfg + 0x6FC0 + vendor * 2, "<H", rng.choice([0, 1, 2, 3, 4, 5, 65535])
            )
        spans = [(obj, 0xB8), (source, 0xB8), (buffer, 0x200), (enabled, 8)]
        for case in range(18000):
            for pointer, size in spans:
                r.uc.mem_write(pointer, rng.randbytes(size))
            r.write(obj, "<Q", cfg)
            r.write(obj + 0x14, "<36f", *[rng.uniform(0, 1e6) for _ in range(36)])
            counts = [rng.randrange(9, 100) for _ in range(2)]
            r.write(obj + 0x10, "<2H", *counts)
            for axis in range(2):
                r.write(source + 0x90 + axis, "<B", rng.randrange(counts[axis]))
                r.write(source + 0x92 + axis, "<B", rng.randrange(counts[axis]))
            r.write(source + 0x94, "<B", rng.randrange(5))
            r.write(enabled, "<B", rng.randrange(2))
            for level in range(3):
                r.write(db + 0x148 + level * 8, "<f", rng.uniform(0.25, 2))
            r.write(buffer, "<16f", *[rng.uniform(-1e4, 1e4) for _ in range(16)])
            address = (0x6963E4, 0x697AE0, 0x697BFC, 0x697C78, 0x697408)[case % 5]
            if address == 0x6963E4:
                args = (obj, rng.randrange(256), enabled)
            elif address == 0x697AE0:
                reverse = rng.randrange(2)
                args = (
                    obj,
                    buffer + rng.randrange(0, 16) * 4,
                    buffer,
                    rng.randrange(10 if reverse else 40),
                    reverse,
                )
            elif address == 0x697BFC:
                args = (
                    obj,
                    buffer,
                    rng.randrange(2),
                    rng.randrange(2),
                    rng.randrange(8, 12),
                    rng.randrange(5),
                )
            else:
                args = (obj, source, rng.randrange(5), enabled)
            before = [bytes(r.uc.mem_read(a, n)) for a, n in spans]
            result = run_zero_signals(r, address, args)
            expected = [bytes(r.uc.mem_read(a, n)) for a, n in spans]
            for (a, n), data in zip(spans, before):
                r.uc.mem_write(a, data)
            actual_return = r.call(address, *args)
            if result is not None:
                self.assertEqual(actual_return, result, (case, hex(address)))
            for index, ((a, n), data) in enumerate(zip(spans, expected)):
                actual = bytes(r.uc.mem_read(a, n))
                self.assertEqual(
                    actual,
                    data,
                    (
                        case,
                        index,
                        hex(address),
                        [
                            (hex(i), x, y)
                            for i, (x, y) in enumerate(zip(actual, data))
                            if x != y
                        ][:12],
                    ),
                )

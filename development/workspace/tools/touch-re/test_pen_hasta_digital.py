import os
import random
import unittest


@unittest.skipUnless(
    os.environ.get("DUO2_STOCK_LIBRARY"), "private oracle not supplied"
)
class HastaDigitalOracleTests(unittest.TestCase):
    def test_messages_and_no_detection(self):
        from stock_runtime import StockRuntime
        from reference_pen_hasta_hook import run_hasta

        r = StockRuntime(os.environ["DUO2_STOCK_LIBRARY"])
        obj, cfg, output, source, bits, powers = [
            r.alloc(n) for n in (0xD0, 8, 0x18, 0x20, 16, 64)
        ]
        r.write(obj + 0xC0, "<Q", cfg)
        r.write(cfg, "<2H", 100, 400)
        r.write(source, "<2Q", powers, bits)
        rng = random.Random(2026110927)
        regions = [
            (obj, 0xD0),
            (output, 0x18),
            (source, 0x20),
            (bits, 16),
            (powers, 64),
        ]
        for case in range(24000):
            r.uc.mem_write(output, rng.randbytes(0x18))
            r.uc.mem_write(bits, bytes(rng.randrange(2) for _ in range(16)))
            r.write(powers, "<16i", *(rng.randrange(-200, 201) for _ in range(16)))
            r.write(
                source + 16,
                "<3B",
                rng.choice([0, 2, 4, 6, 8]),
                6 if case % 2 == 0 else 7 if case % 7 else rng.randrange(8),
                int(case % 19 != 0),
            )
            r.write(source + 20, "<I", case // 2)
            before = [bytes(r.uc.mem_read(a, n)) for a, n in regions]
            no_detection = case % 31 == 0
            run_hasta(r, obj, output, None if no_detection else source)
            expected = [bytes(r.uc.mem_read(a, n)) for a, n in regions]
            for (a, n), data in zip(regions, before):
                r.uc.mem_write(a, data)
            r.call(0x68D518 if no_detection else 0x687DA8, obj, output, source)
            for region, ((a, n), data) in enumerate(zip(regions, expected)):
                actual = bytes(r.uc.mem_read(a, n))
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
                        ],
                    ),
                )

    def test_identity_aggregation(self):
        from stock_runtime import StockRuntime
        from pen_hasta_digital import HastaDigital

        r = StockRuntime(os.environ["DUO2_STOCK_LIBRARY"])
        obj, source, output = r.alloc(0xD0), r.alloc(0x20), r.alloc(0x18)
        rng = random.Random(2026110928)
        for case in range(18000):
            # Six-part runs with a start marker at every possible position,
            # interrupted cycles and occasional duplicate markers.
            phase = case % 6
            if phase == 0:
                r.uc.mem_write(obj, bytes(0xD0))
            r.uc.mem_write(obj + 0x9C, bytes(rng.randrange(2) for _ in range(11)))
            r.uc.mem_write(output, rng.randbytes(0x18))
            cycle = case if case % 83 else case + 1
            kind = int(phase != (case // 6) % 6)
            if case % 43 == 0:
                kind = 0
            r.write(source + 20, "<I", cycle)
            model = HastaDigital(bytes(r.uc.mem_read(obj, 0xD0)), (100, 400))
            result = bytearray(r.uc.mem_read(output, 0x18))
            expected = model.pen_id(kind, cycle, result)
            actual = r.call(0x68AFB8, obj, kind, source, output)
            self.assertEqual(bool(actual & 1), expected, case)
            self.assertEqual(bytes(r.uc.mem_read(obj, 0xD0)), model.data, case)
            self.assertEqual(bytes(r.uc.mem_read(output, 0x18)), result, case)

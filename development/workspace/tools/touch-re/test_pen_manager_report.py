import math
import os
import random
import struct
import unittest


@unittest.skipUnless(
    os.environ.get("DUO2_STOCK_LIBRARY"), "private oracle not supplied"
)
class ManagerReportTests(unittest.TestCase):
    def test_complete_memory(self):
        from stock_runtime import StockRuntime
        from unicorn import arm64_const as arm
        from reference_pen_manager_report_hook import prepare_report

        r = StockRuntime(os.environ["DUO2_STOCK_LIBRARY"])
        rng = random.Random(2026110983)
        obj, source, output, flags, cfg = [
            r.alloc(n) for n in (0x3500, 20, 32, 8, 0x100)
        ]
        database = r.read(0xC2DF90, "<Q")[0]
        guard = r.read(0xC2DF88, "<Q")[0]
        r.write(database, "<Q", cfg)
        r.write(guard, "<B", 1)

        def sincos(sine, cosine, *unused):
            value = struct.unpack(
                "<d", struct.pack("<Q", r.uc.reg_read(arm.UC_ARM64_REG_D0))
            )[0]
            r.write(sine, "<d", math.sin(value))
            r.write(cosine, "<d", math.cos(value))

        r.callbacks["sincos"] = sincos
        spans = [(obj, 0x3500), (source, 20), (output, 32), (0xD2A140, 8)]
        for case in range(12000):
            for p, n in spans:
                r.uc.mem_write(p, rng.randbytes(n))
            r.write(obj + 0x1C0, "<3Q", flags, flags + 1, flags + 2)
            r.write(flags, "<3B", *(rng.randrange(2) for _ in range(3)))
            r.write(cfg + 0x48, "<B", rng.randrange(3))
            r.write(
                source + 14,
                "<2H",
                rng.choice([65535, rng.randrange(65535)]),
                rng.choice([65535, rng.randrange(65535)]),
            )
            timestamp = rng.randrange(65536)
            r.write(
                0xD2A140,
                "<I",
                rng.choice(
                    [
                        timestamp,
                        timestamp + 149,
                        timestamp + 150,
                        timestamp - 1,
                        0xFFFFFFFF,
                    ]
                )
                & 0xFFFFFFFF,
            )
            args = [obj, source, output, timestamp, rng.randrange(3)]
            before = [bytes(r.uc.mem_read(p, n)) for p, n in spans]
            prepare_report(r, *args)
            expected = [bytes(r.uc.mem_read(p, n)) for p, n in spans]
            for (p, n), data in zip(spans, before):
                r.uc.mem_write(p, data)
            r.call(0x363878, *args)
            for index, ((p, n), data) in enumerate(zip(spans, expected)):
                actual = bytes(r.uc.mem_read(p, n))
                self.assertEqual(
                    actual,
                    data,
                    (
                        case,
                        index,
                        [
                            (hex(i), a, b)
                            for i, (a, b) in enumerate(zip(actual, data))
                            if a != b
                        ][:12],
                    ),
                )

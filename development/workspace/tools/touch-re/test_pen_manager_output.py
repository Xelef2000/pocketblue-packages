import math
import os
import random
import struct
import unittest


@unittest.skipUnless(
    os.environ.get("DUO2_STOCK_LIBRARY"), "private oracle not supplied"
)
class ManagerOutputTests(unittest.TestCase):
    def test_complete_memory(self):
        from stock_runtime import StockRuntime
        from unicorn import arm64_const as arm
        from reference_pen_manager_output_hook import update_reporter

        r = StockRuntime(os.environ["DUO2_STOCK_LIBRARY"])
        rng = random.Random(2026110986)
        obj, source, output, flags, cfg = [
            r.alloc(n) for n in (0x3520, 20, 32, 8, 0xD00)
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
        history = r.alloc(0x170)
        posture = r.read(0xC2DFD0, "<Q")[0]
        pguard = r.read(0xC2DFC8, "<Q")[0]
        r.write(pguard, "<B", 1)
        spans = [(obj, 0x3520), (source, 20), (output, 32), (0xD2A140, 8)]
        for case in range(3000):
            for p, n in spans:
                r.uc.mem_write(p, rng.randbytes(n))
            r.write(obj + 0x1C0, "<3Q", flags, flags + 1, flags + 2)
            r.write(flags, "<3B", *(rng.randrange(2) for _ in range(3)))
            r.write(cfg + 0x48, "<B", rng.randrange(3))
            r.write(cfg + 0x38, "<B", rng.randrange(5))
            r.write(cfg + 0x863, "<B", rng.randrange(2))
            r.write(cfg + 0x68, "<I", rng.randrange(10000))
            r.write(posture + 4, "<I", rng.randrange(2))
            r.write(posture + 0x20, "<B", rng.randrange(2))
            r.write(posture + 0x30, "<I", rng.randrange(1000))
            r.write(obj + 0x34F8, "<Q", history)
            r.write(history + 0x30, "<I", rng.getrandbits(32))
            r.write(obj + 0x47F, "<B", rng.randrange(10))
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
            rng.randrange(3)  # Preserve the established deterministic fixture sequence.
            before = [bytes(r.uc.mem_read(p, n)) for p, n in spans]
            update_reporter(r, obj)
            expected = [bytes(r.uc.mem_read(p, n)) for p, n in spans]
            for (p, n), data in zip(spans, before):
                r.uc.mem_write(p, data)
            r.call(0x361944, obj)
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

import os
import random
import struct
import unittest


@unittest.skipUnless(
    os.environ.get("DUO2_STOCK_LIBRARY") and os.environ.get("DUO2_ANDROID_LIBM"),
    "private oracles not supplied",
)
class SnrOracleTests(unittest.TestCase):
    def test_whole_stage(self):
        from stock_runtime import StockRuntime
        from stock_acosf import StockAcosf
        from pen_snr import run_snr

        r = StockRuntime(os.environ["DUO2_STOCK_LIBRARY"])
        StockAcosf(os.environ["DUO2_ANDROID_LIBM"]).install(r)
        raw, source, output = [r.alloc(n) for n in (0xD90, 0x18, 36)]
        rng = random.Random(2026110932)
        for case in range(12000):
            data = bytearray(rng.randbytes(0xD90))
            incoming = bytearray(rng.randbytes(0x18))
            struct.pack_into("<Q", incoming, 0, raw)
            incoming[8:10] = bytes([case % 5, (case // 5) % 2])
            struct.pack_into("<I", incoming, 12, case % 9)
            incoming[16:18] = bytes([rng.randrange(1, 40), rng.randrange(1, 40)])
            for bank in range(2):
                for axis in range(2):
                    selector = rng.randrange(16)
                    data[0xD8C + bank * 2 + axis] = selector
                    offset = (0x300 if axis == 0 else 0) + selector * 0x30
                    data[offset + 0x2E] = rng.randrange(incoming[16 + axis])
                    if case % 7 == 0:
                        data[offset + 8 : offset + 0x2C] = bytes(36)
            expected = run_snr(data, incoming)
            r.uc.mem_write(raw, bytes(data))
            r.uc.mem_write(source, bytes(incoming))
            r.call(0x69C424, source, output)
            self.assertEqual(
                bytes(r.uc.mem_read(output, 36)),
                expected,
                (case, struct.unpack("<9f", expected), r.read(output, "<9f")),
            )

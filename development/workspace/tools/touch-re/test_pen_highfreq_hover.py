import os
import random
import unittest


@unittest.skipUnless(
    os.environ.get("DUO2_STOCK_LIBRARY"), "private oracle not supplied"
)
class HighfreqHoverTests(unittest.TestCase):
    def test_complete_memory(self):
        from stock_runtime import StockRuntime
        from reference_pen_highfreq_hover_hook import run_highfreq_hover

        r = StockRuntime(os.environ["DUO2_STOCK_LIBRARY"])
        sizes = (0xD68, 0x408, 8, 0x4C0, 0x948)
        addresses = [r.alloc(n) for n in sizes[:-1]] + [r.read(0xC2E238, "<Q")[0]]
        rng = random.Random(2026110950)
        for case in range(16000):
            for a, n in zip(addresses, sizes):
                r.uc.mem_write(a, rng.randbytes(n))
            obj, source, profile, cfg, db = addresses
            r.write(obj + 0x10, "<Q", profile)
            r.write(obj + 0x110, "<Q", cfg)
            r.write(source + 0x2B0, "<B", rng.randrange(4))
            r.write(source + 0x2B7, "<B", rng.randrange(4))
            r.write(source + 0x2B8, "<B", rng.randrange(4))
            r.write(source + 0x2B9, "<B", rng.randrange(2))
            r.write(source + 0x3F8, "<B", rng.randrange(3))
            for offset in (0x41, 0x42, 0x45, 0x46):
                r.write(source + offset, "<B", rng.randrange(2))
            r.write(obj + 0xE0, "<I", rng.randrange(3))
            r.write(obj + 0xFC, "<I", rng.choice([0, 1, 9, 10, 0xFFFFFFFF]))
            r.write(obj + 0x100, "<f", rng.random() * 1e6)
            for offset in (0x4B4, 0x4B8, 0x4BC):
                r.write(cfg + offset, "<f", rng.random())
            for vendor in range(4):
                r.write(db + 0x148 + vendor * 8, "<f", rng.random() * 2)
            if case % 2:
                r.write(obj + 0xB60, "<B", r.read(source + 0x2B7, "<B")[0])
                r.write(obj + 0xB5C, "<I", r.read(source + 0x2A8, "<I")[0])
                r.write(obj + 0xB64, "<I", r.read(source + 0x2AC, "<I")[0])
            peaks = [rng.randrange(256) for _ in range(2)]
            if case % 7 == 0:
                peaks[0] = r.read(obj + 0xD4, "<B")[0]
            before = [bytes(r.uc.mem_read(a, n)) for a, n in zip(addresses, sizes)]
            run_highfreq_hover(r, obj, source, *peaks)
            expected = [bytes(r.uc.mem_read(a, n)) for a, n in zip(addresses, sizes)]
            for a, data in zip(addresses, before):
                r.uc.mem_write(a, data)
            r.call(0x66DCFC, obj, source, *peaks)
            for index, (a, n, data) in enumerate(zip(addresses, sizes, expected)):
                actual = bytes(r.uc.mem_read(a, n))
                self.assertEqual(
                    actual,
                    data,
                    (
                        case,
                        index,
                        [
                            (hex(i), x, y)
                            for i, (x, y) in enumerate(zip(actual, data))
                            if x != y
                        ][:12],
                    ),
                )

import os, random, struct, unittest


@unittest.skipUnless(
    os.environ.get("DUO2_STOCK_LIBRARY"), "private oracle not supplied"
)
class PenWindowOracleTests(unittest.TestCase):
    def test_delivery_and_ready_queue(self):
        from stock_runtime import StockRuntime
        from pen_parser_sections import PenSections

        r = StockRuntime(os.environ["DUO2_STOCK_LIBRARY"])
        obj, info = r.alloc(0x7000), r.alloc(0xECEC)
        rng = random.Random(2026110907)
        masks = r.read(0x2A3574, "<6I")
        for case in range(4000):
            parser = bytearray(rng.randbytes(0x7000))
            original = rng.randbytes(0xECEC)
            struct.pack_into("<Q", parser, 0x14, info)
            struct.pack_into("<I", parser, 0x85B, rng.choice((0, 255, 65535)))
            for i in range(7):
                base = 0x863 + i * 0xE30
                parser[base + 0x1D] = rng.randrange(17)
                parser[base + 0xDDC] = rng.randrange(9)
                struct.pack_into(
                    "<I", parser, base + 0x30, rng.choice((0, 6, 7, 8, 9, 10, 11, 12))
                )
                struct.pack_into("<I", parser, base - 4, rng.choice((0, 0x928, 0x920)))
            r.uc.mem_write(obj, bytes(parser))
            r.uc.mem_write(info, original)
            stage = PenSections(parser, original, (20, 30))
            if case % 2:
                result = stage.ready(masks)
                actual = bool(r.call(0x34FC38, obj) & 1)
                self.assertEqual(result, actual, case)
            else:
                i = case % 7
                stage.copy_window(i)
                r.call(0x34F4CC, obj, obj + 0x863 + i * 0xE30)
            for ptr, expected in ((obj, stage.parser), (info, stage.info)):
                actual = bytes(r.uc.mem_read(ptr, len(expected)))
                if actual != expected:
                    self.fail(
                        (
                            case,
                            hex(ptr - obj),
                            [
                                (hex(i), a, b)
                                for i, (a, b) in enumerate(zip(actual, expected))
                                if a != b
                            ][:20],
                        )
                    )

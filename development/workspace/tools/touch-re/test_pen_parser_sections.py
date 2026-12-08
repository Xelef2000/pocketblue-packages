import os, random, struct, unittest


@unittest.skipUnless(
    os.environ.get("DUO2_STOCK_LIBRARY"), "private oracle not supplied"
)
class PenSectionsOracleTests(unittest.TestCase):
    def test_complete_section_updates(self):
        from stock_runtime import StockRuntime
        from pen_parser_sections import PenSections

        r = StockRuntime(os.environ["DUO2_STOCK_LIBRARY"])
        obj, info, raw, ants = (
            r.alloc(0x7000),
            r.alloc(0xECEC),
            r.alloc(2048),
            r.alloc(4),
        )
        timer, vt, stub = r.alloc(64), r.alloc(64), r.alloc(16)
        r.write(timer, "<Q", vt)
        r.write(vt + 24, "<Q", stub)
        r.uc.mem_write(stub, bytes.fromhex("000080d2c0035fd6"))
        feedback = r.symbol("_ZZN15FeedbackManager8InstanceEvE8instance")
        r.write(r.symbol("_ZGVZN15FeedbackManager8InstanceEvE8instance"), "<B", 1)
        rng = random.Random(2026110906)
        entries = {
            87: (0x33FC88, 64),
            89: (0x340994, 64),
            90: (0x340FB0, 148),
            91: (0x341C4C, 212),
            93: (0x344774, 12),
            88: (0x340278, 96),
            128: (0x349608, 100),
            92: (0x342840, 12),
            99: (0x33F10C, 4),
            94: (0x344B4C, 28),
            98: (0x345978, 16),
            95: (0x344F30, 16),
            0: (0x33CD8C, 8),
        }
        for case in range(13000):
            kind = list(entries)[case % len(entries)]
            address, length = entries[kind]
            initial = rng.randbytes(0x7000)
            original = rng.randbytes(0xECEC)
            r.uc.mem_write(obj, initial)
            r.uc.mem_write(info, original)
            r.write(obj + 0x6BAF, "<Q", timer)
            r.write(feedback + 0x348, "<B", 123)
            r.write(obj + 0x14, "<Q", info)
            r.write(obj + 0x2C, "<Q", ants)
            counts = (rng.randrange(1, 73), rng.randrange(1, 73))
            r.write(ants, "<2H", *counts)
            data = bytearray(rng.randbytes(2048))
            data[0] = kind
            if kind == 95:
                data[9] = rng.choice((0, 6, 7, 8, 9, 10, 11, 12))
                data[8] = rng.randrange(4)
                data[11] = rng.randrange(3)
            if kind == 94:
                r.write(obj + 0x20, "<2H", *(rng.randrange(74) for _ in range(2)))
            if kind == 98:
                data[16] = rng.randrange(11)
                data[17] = rng.randrange(4)
                data[18] = rng.choice((0, 6, 7, 8, 9, 10, 11, 12, 17))
            if kind == 91:
                length = 8 + 4 * sum(counts if case % 2 else (n // 2 for n in counts))
            if kind == 92:
                data[8] = rng.randrange(17)
                data[9] = rng.randrange(4)
                data[13] = rng.choice((0, 6, 7, 8, 9, 10, 11, 12))
                length = 12 + 96 * data[8]
            if case % 7 == 0:
                length += 1
            struct.pack_into("<H", data, 2, length)
            if kind == 90:
                data[149] = rng.choice((0, 6, 7, 8, 9, 10, 11, 12))
                data[150] = rng.randrange(4)
            r.uc.mem_write(raw, bytes(data))
            stage = PenSections(bytes(r.uc.mem_read(obj, 0x7000)), original, counts)
            result = stage.apply(data)
            actual = r.call(address, obj, raw) & 0xFFFFFFFF
            self.assertEqual(actual, result, (case, kind))
            for pointer, expected in ((obj, stage.parser), (info, stage.info)):
                actual = bytes(r.uc.mem_read(pointer, len(expected)))
                if actual != expected:
                    self.fail(
                        (
                            case,
                            kind,
                            [
                                (hex(i), a, b)
                                for i, (a, b) in enumerate(zip(actual, expected))
                                if a != b
                            ][:10],
                        )
                    )
            self.assertEqual(bytes(r.uc.mem_read(raw, len(data))), data)
            self.assertEqual(
                r.read(feedback + 0x348, "<B")[0],
                123 if stage.protocol_update is None else int(stage.protocol_update),
            )

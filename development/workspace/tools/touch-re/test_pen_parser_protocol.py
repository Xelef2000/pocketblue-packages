import struct, unittest
from pen_parser_sections import PenSections


class PenParserProtocolTests(unittest.TestCase):
    def stage(self):
        return PenSections(bytes(0x7000), bytes(0xECEC), (20, 30))

    def test_cycle_header_and_lift(self):
        payload = struct.pack("<BBHBBHI", 0, 0, 8, 0, 2, 31, 12345) + bytes(
            (99, 0, 4, 0, 1, 0, 0, 0, 255, 0, 0, 0)
        )
        stage = self.stage()
        stage.process(payload)
        self.assertEqual(struct.unpack_from("<I", stage.info, 0xD808)[0], 12345)
        self.assertTrue(stage.ready((147, 2, 2, 0, 0, 134)))
        self.assertTrue(stage.ready((147, 2, 2, 0, 0, 134)))
        stage.process(bytes((255, 0, 0, 0)))
        self.assertFalse(stage.ready((147, 2, 2, 0, 0, 134)))

    def test_unsupported_and_truncated_payloads(self):
        for payload in (
            b"\0",
            bytes((87, 0, 64, 0)),
            bytes((1, 0, 0, 0)),
            bytes((0, 0, 0, 0)),
            bytes((255, 0, 0, 0)) * 101,
        ):
            with self.subTest(payload=payload[:8]), self.assertRaises(ValueError):
                self.stage().process(payload)

    def test_delivered_window_rejects_unbounded_indices(self):
        stage = self.stage()
        for field, invalid in ((0x1D, 17), (0xDDC, 9)):
            stage.parser[0x863 + field] = invalid
            with self.assertRaises(ValueError):
                stage.copy_window(0)
            stage.parser[0x863 + field] = 0

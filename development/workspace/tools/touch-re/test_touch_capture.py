import base64
import json
from pathlib import Path
import tempfile
import struct
import unittest
from touch_capture import paired_records, heat_sections, TOUCH_REPORT_REGIONS


class PairedTouchTests(unittest.TestCase):
    # Two descriptor-defined input reports, each one ID and two payload bytes.
    descriptor = bytes.fromhex('8501750895028102850295028102')

    def read(self, rows):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'capture.jsonl'
            path.write_text(''.join(json.dumps(row)+'\n' for row in rows))
            return list(paired_records(path, self.descriptor))

    def rows(self):
        return [dict(kind='metadata', clock='CLOCK_MONOTONIC'),
                dict(kind='hid', seq=1, read_mono_ns=123,
                     bytes=base64.b64encode(bytes.fromhex('011122023344')).decode()),
                dict(kind='end')]

    def test_bundle(self):
        self.assertEqual(self.read(self.rows()), [(123, bytes.fromhex('011122')),
                                                 (123, bytes.fromhex('023344'))])

    def test_incomplete_and_duplicate_footer(self):
        for rows in (self.rows()[:-1], self.rows()[1:], self.rows()+[dict(kind='end')]):
            with self.assertRaises(ValueError):
                self.read(rows)

    def test_loss_and_sequence(self):
        rows = self.rows()
        rows.insert(2, dict(kind='event', type=0, code=3))
        with self.assertRaises(ValueError):
            self.read(rows)
        rows = self.rows()
        rows[1]['seq'] = 2
        with self.assertRaises(ValueError):
            self.read(rows)

    def test_bad_bundle(self):
        rows = self.rows()
        rows[1]['bytes'] = base64.b64encode(b'\x01\x02').decode()
        with self.assertRaises(ValueError):
            self.read(rows)

    def test_sections_and_padding(self):
        heat = struct.pack('<IHBBII', 646, 0x100, 1, 8, 0, 630) + bytes(630)
        aux = struct.pack('<IHB', 123, 0xff00, 0) + bytes(116)
        frame = bytearray(1000)
        frame[0] = 10
        struct.pack_into('<I', frame, 3, 776)
        frame[10:779] = heat+aux
        self.assertEqual(heat_sections(frame), (10, (663, 116)))
        frame[779:] = b'\xff' * 221  # HID padding must not become another section
        self.assertEqual(heat_sections(frame), (10, (663, 116)))
        struct.pack_into('<I', frame, 3, 130)
        frame[10:133] = aux
        self.assertEqual(heat_sections(frame), (None, (17, 116)))
        struct.pack_into('<I', frame, 10, 124)
        with self.assertRaises(ValueError):
            heat_sections(frame)

    def test_mixed_and_auxiliary_report_families(self):
        heat = struct.pack('<IHBBII', 646, 0x100, 1, 8, 0, 630) + bytes(630)
        aux = struct.pack('<IHB', 151, 0xff00, 0) + bytes(144)
        for rid, region in TOUCH_REPORT_REGIONS.items():
            self.assertEqual(region, int(rid >= 0x3a))
            sections = aux if rid in (8, 0x3a) else heat+aux
            frame = bytearray(1540 if rid in (11, 0x3d) else 1000)
            frame[0] = rid
            struct.pack_into('<I', frame, 3, len(sections)+7)
            frame[10:10+len(sections)] = sections
            expected = (None, (17, 144)) if rid in (8, 0x3a) else (10, (663, 144))
            self.assertEqual(heat_sections(frame), expected)
        frame[0] = 0x30
        with self.assertRaises(ValueError):
            heat_sections(frame)

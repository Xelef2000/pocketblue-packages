import base64
import hashlib
import importlib.util
import os
from pathlib import Path
import struct
import unittest

from pen_history_fixture import from_snapshot, validate_history


def empty_history():
    data = bytearray(241)
    struct.pack_into('<IHBBB', data, 0, 0x4157, 2, 0, 0, 0)
    return bytes(data)


class HistoryTests(unittest.TestCase):
    def test_valid_snapshot(self):
        data = empty_history()
        snapshot = {'library_sha256': 'test', 'pen_history': {
            'storage_key_1_base64': base64.b64encode(data).decode(),
            'storage_key_1_sha256': hashlib.sha256(data).hexdigest()}}
        self.assertEqual(from_snapshot(snapshot, 'test'), data)
        with self.assertRaises(ValueError):
            from_snapshot(snapshot, 'different')
        snapshot['pen_history']['storage_key_1_sha256'] = 'bad'
        with self.assertRaises(ValueError):
            from_snapshot(snapshot, 'test')

    def test_bad_headers_and_lengths(self):
        for offset, value in ((0, 0), (4, 3), (6, 9), (7, 8), (8, 8)):
            data = bytearray(empty_history())
            data[offset] = value
            with self.assertRaises(ValueError):
                validate_history(bytes(data))
        for data in (b'', empty_history()[:-1], empty_history() + b'\0'):
            with self.assertRaises(ValueError):
                validate_history(data)


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private stock library not supplied')
class StockHistoryTests(unittest.TestCase):
    def test_explicit_history_uses_storage_read(self):
        spec = importlib.util.spec_from_file_location('init', Path(__file__).with_name('probe-pen-init.py'))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        r, manager, reads = module.initialize(os.environ['DUO2_STOCK_LIBRARY'], recent_pens=empty_history())
        self.assertTrue(next(item for item in reads if item['key'] == 1)['present'])
        db = r.read(manager + 0x34f8, '<Q')[0] + 0x2c
        self.assertEqual(r.read(db + 0x1a, '<B')[0], 0)
        self.assertEqual(r.read(db + 0x118, '<B')[0], 62)

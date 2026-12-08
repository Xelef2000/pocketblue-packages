import itertools
import os
import unittest

from pen_digital_mapping import button_message, mapped_tool


class MappingTests(unittest.TestCase):
    def test_default_mapping(self):
        self.assertEqual([mapped_tool(a, b) for a, b in
                          itertools.product(range(2), repeat=2)], [1, 2, 3, 1])
        self.assertEqual(mapped_tool(1, 0, 128), 1)

    def test_reject_invalid(self):
        with self.assertRaises(ValueError):
            mapped_tool(2, 0)
        with self.assertRaises(ValueError):
            button_message(0, 1, 256)


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private stock library not supplied')
class StockMappingTests(unittest.TestCase):
    def test_button_messages(self):
        from stock_runtime import StockRuntime
        r = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        obj, out = r.alloc(0x100), r.alloc(24)
        for a, b, aux in itertools.product(range(2), range(2), range(256)):
            r.write(obj + 0x9c, '<BB', a, b)
            r.write(obj + 0xa5, '<B', aux)
            actual = r.call(0x68ac78, obj, out)
            self.assertEqual((actual, r.read(out + 12, '<B')[0]),
                             button_message(a, b, aux))

    def test_mapping_branch_all_bytes(self):
        from stock_runtime import StockRuntime
        r = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        obj, cfg, src = r.alloc(0x1800), r.alloc(0x300), r.alloc(0x100)
        r.write(obj, '<Q', cfg)
        r.write(src + 0xb0, '<B', 3)
        # Each selectable mapping spans all bytes; simultaneous flags ignore it.
        for a, b, value, detection in itertools.product(range(2), range(2), range(256), range(2)):
            r.write(cfg + 0x24c, '<BB', value, 255 - value)
            r.write(src + 0xdc, '<BB', a, b)
            r.write(src + 0xd0, '<I', detection)
            r.write(obj + 0x168c, '<I', 99)
            r.call(0x5f1230, obj, src)
            self.assertEqual(r.read(obj + 0x168c, '<I')[0],
                             mapped_tool(a, b, value, 255 - value))

import unittest
from hid_bundles import report_layout, split_bundle


class FramingTests(unittest.TestCase):
    def test_lengths_and_collection(self):
        # Vendor collection, ID1: 3 bytes input, 1 byte output; ID2: 3 bits input.
        desc = bytes.fromhex('0600ff0901a1018501750895038102950191028502750195038102c0')
        layout = report_layout(desc)
        self.assertEqual(layout['input', 1]['bytes'], 4)
        self.assertEqual(layout['output', 1]['bytes'], 2)
        self.assertEqual(layout['input', 2]['bytes'], 2)
        self.assertEqual(layout['input', 1]['collections'], [((0, 1, 0xff000001),)])

    def test_distinct_identical_usage_collections(self):
        desc = bytes.fromhex('0600ff0901a1018501750895018102c00901a10185028102c0')
        layout = report_layout(desc)
        self.assertNotEqual(layout['input', 1]['collections'], layout['input', 2]['collections'])

    def test_bundle(self):
        self.assertEqual(split_bundle(bytes.fromhex('010203040209'), {1: 4, 2: 2}),
                         [(0, bytes.fromhex('01020304')), (4, bytes.fromhex('0209'))])

    def test_bad_bundles(self):
        for data, lengths in [(b'', {1: 2}), (b'\x02', {1: 2}),
                              (b'\x01', {1: 2}), (b'\x01', {0: 1})]:
            with self.subTest(data=data, lengths=lengths), self.assertRaises(ValueError):
                split_bundle(data, lengths)

    def test_push_pop(self):
        desc = bytes.fromhex('8501750895018102a48502751095028102b48102')
        layout = report_layout(desc)
        self.assertEqual(layout['input', 1]['bytes'], 3)
        self.assertEqual(layout['input', 2]['bytes'], 5)

    def test_malformed(self):
        for data in ('fe', '76ff', 'b4', 'c0', 'a101', '8500', 'a4'):
            with self.subTest(data=data), self.assertRaises(ValueError):
                report_layout(bytes.fromhex(data))


if __name__ == '__main__':
    unittest.main()

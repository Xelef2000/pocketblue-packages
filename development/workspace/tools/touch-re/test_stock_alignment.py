"""Optional isolated stock-reader tests using synthetic factory records only."""
import os
import struct
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private stock library not supplied')
class AlignmentTests(unittest.TestCase):
    def read_offsets(self, values, region=0, present=True):
        from stock_runtime import StockRuntime
        r = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        reader, config, storage, vtable = (r.alloc(n) for n in (64, 16, 8, 32))
        r.write(config, '<f', 1.0)
        r.write(config + 7, '<B', 1)
        r.write(reader + 0x18, '<Q', config)
        r.write(reader + 0x20, '<Q', storage)
        r.write(reader + 0x30, '<I', region)
        r.write(storage, '<Q', vtable)
        calls = []

        def read(this, key, buffer, length, *unused):
            self.assertEqual((this, key, r.read(length, '<I')[0]), (storage, 3, 24))
            calls.append(key)
            if not present:
                return 1
            # Deliberately unrelated leading fields: the reader must not use
            # them as the two current offsets.
            r.uc.mem_write(buffer, struct.pack('<IfIIff', 7, -15.0, 2, 2, *values))
            return 0

        r.callbacks['research_alignment_read'] = read
        r.write(vtable + 16, '<Q', r._external_address('research_alignment_read'))
        status = r.call(0x39be74, reader)
        self.assertEqual(calls, [3])
        return status, r.read(reader + 8, '<ff')

    def test_scales_trailing_floats_and_swaps_regions(self):
        for region in (0, 1):
            status, offsets = self.read_offsets((120.0, -80.0), region)
            self.assertEqual(status, 0)
            expected = (.12, -.08) if region == 0 else (-.08, .12)
            for actual, wanted in zip(offsets, expected):
                self.assertAlmostEqual(actual, wanted, places=6)

    def test_missing_storage_does_not_supply_offsets(self):
        self.assertEqual(self.read_offsets((120.0, -80.0), present=False), (3, (0.0, 0.0)))

    def test_rejects_outside_range(self):
        status, offsets = self.read_offsets((3000.0, 100.0))
        self.assertEqual(status, 2)
        self.assertEqual(offsets, (0.0, 0.0))


if __name__ == '__main__':
    unittest.main()

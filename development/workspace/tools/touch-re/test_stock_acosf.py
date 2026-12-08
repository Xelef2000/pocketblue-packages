"""Optional private-binary regression: set DUO2_STOCK_LIBM to pinned libm.so."""
import math
import os
import struct
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBM'), 'private Android libm not supplied')
class StockAcosfTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from stock_acosf import StockAcosf
        cls.oracle = StockAcosf(os.environ['DUO2_STOCK_LIBM'])

    def test_domain_is_nan_not_clamped(self):
        for bits in (0x3f800001, 0xbf800001, 0x7f800000, 0xff800000):
            with self.subTest(bits=hex(bits)):
                output, flags = self.oracle.evaluate(bits)
                self.assertTrue(math.isnan(struct.unpack('<f', struct.pack('<I', output))[0]))
                self.assertEqual(flags & 1, 1)

    def test_endpoints(self):
        self.assertEqual(self.oracle.evaluate(0x3f800000), (0, 0))
        self.assertEqual(self.oracle.evaluate(0xbf800000)[0], 0x40490fdb)
        self.assertEqual(self.oracle.evaluate(0)[0], 0x3fc90fdb)

    def test_sticky_status_preserved(self):
        self.assertEqual(self.oracle.evaluate(0x3f800000, fpsr=0x10), (0, 0x10))
        self.assertEqual(self.oracle.evaluate(0x3f800001, fpsr=0x10)[1], 0x11)

    def test_finite_sanity(self):
        for value in (-0.99, -0.5, 0.25, 0.5, 0.99):
            bits = struct.unpack('<I', struct.pack('<f', value))[0]
            value = struct.unpack('<f', struct.pack('<I', bits))[0]
            output, flags = self.oracle.evaluate(bits)
            actual = struct.unpack('<f', struct.pack('<I', output))[0]
            self.assertAlmostEqual(actual, math.acos(value), delta=3e-7)
            self.assertFalse(flags & 1)


if __name__ == '__main__':
    unittest.main()

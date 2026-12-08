import os
import random
import struct
import unittest
from touch_report import floor_i32, report_fields


class ReportTests(unittest.TestCase):
    def test_floor_and_saturation(self):
        self.assertEqual([floor_i32(v) for v in (-1.25, 1.25, -0., float('nan'),
                                                float('inf'), -float('inf'))],
                         [-2, 1, 0, 0, 2147483647, -2147483648])

    def test_state_precedence(self):
        self.assertEqual(report_fields((0.,)*4, 0, 1)[0], 0)
        self.assertEqual(report_fields((0.,)*4, 0, 2)[0], 7)
        self.assertEqual(report_fields((0.,)*4, 255, 2)[0], 2)


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
class ReportOracleTests(unittest.TestCase):
    def test_full_record_and_input_preservation(self):
        from stock_runtime import StockRuntime
        from reference_touch_report_hook import calculate
        r = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        source, target = r.alloc(24), r.alloc(32)
        rng = random.Random(2026110801)
        special = [0, 0x80000000, 0x7f800000, 0xff800000, 0x7fc00000,
                   0x7f800001, 0x4f000000, 0xcf000000, 0x4effffff, 1, 0x80000001]
        for i in range(6000):
            raw = bytearray(rng.randbytes(24))
            if i % 2:
                struct.pack_into('<4f', raw, 0, *(rng.uniform(-20000, 20000) for _ in range(4)))
            elif i < len(special)*2:
                struct.pack_into('<4I', raw, 0, *([special[i//2]]*4))
            raw[20], raw[21] = ((0, 0), (1, 0), (0, 1), (1, 1), (255, 2),
                                (0, 255), (2, 1))[i % 7]
            before = rng.randbytes(32)
            r.uc.mem_write(source, bytes(raw))
            r.uc.mem_write(target, before)
            timestamp = rng.getrandbits(64)
            calculate(r, target, source, timestamp)
            expected = bytes(r.uc.mem_read(target, 32))
            r.uc.mem_write(target, before)
            r.call(0x392bf8, 0, target, source, timestamp)
            self.assertEqual(bytes(r.uc.mem_read(target, 32)), expected, i)
            self.assertEqual(bytes(r.uc.mem_read(source, 24)), bytes(raw), i)

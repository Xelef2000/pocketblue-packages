import os
import random
import struct
import unittest
from touch_panel_pair import PanelFrame, paired_cycle, stitch_panels


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
class PanelPairOracleTests(unittest.TestCase):
    def test_portable_pairing_against_whole_native_routines(self):
        from stock_runtime import StockRuntime
        from unicorn import UC_HOOK_CODE, arm64_const as arm
        r = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        parser, info, cfg = [r.alloc(n) for n in (0x7000, 0x20000, 128)]
        r.write(r.symbol('g_EosTraceLoggingSeverity'), '<I', 0)
        for ptr in (0xc2dfc8, 0xc2df88):
            r.write(r.read(ptr, '<Q')[0], '<B', 1)
        r.write(r.read(0xc2df90, '<Q')[0], '<Q', cfg)
        def callback(uc, address, size, unused):
            uc.reg_write(arm.UC_ARM64_REG_X0, left if address == 0xc28d00 else 1-left)
            uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))
        for address in (0xc28d00, 0xc29260):
            r.uc.hook_add(UC_HOOK_CODE, callback, begin=address, end=address)
        rng = random.Random(20261108117)
        for case in range(3000):
            left = case % 2
            vertical = case % 3 == 0
            flip = case % 4 == 0
            dimension = rng.choice((0, 1, 14, 30, 60))
            rows = rng.choice((0, 1, 15, 21, 31, 60))
            r.uc.mem_write(parser, rng.randbytes(r.heap-parser))
            r.write(parser+0x20, '<2H', dimension, rows)
            r.write(cfg+0x46, '<B', int(flip))
            r.write(cfg+0x48, '<B', int(vertical))
            panels = []
            cycle = rng.randrange(65536)
            for region in range(2):
                p = info+region*0xecec
                r.write(p, '<B', rng.randrange(3))
                r.write(p+4, '<B', rng.randrange(3))
                r.write(p+7, '<B', rng.randrange(3))
                r.write(p+0xd0e4, '<B', rng.randrange(3))
                r.write(p+0xd80c, '<H', cycle if region == 0 or case % 2 else rng.randrange(65536))
                r.write(p+0xd827, '<B', rng.randrange(17))
                read = lambda off, fmt: r.read(p+off, fmt)[0]
                panels.append(PanelFrame(read(0, '<B'), read(0xd0e4, '<B'), read(0xd80c, '<H'),
                    bytes(r.uc.mem_read(p+0x2164, 0xb468)), tuple(r.read(p+0xd828, '<16H')),
                    read(0xd827, '<B'), read(4, '<B'), tuple(r.read(p+0xd849, '<2B')), read(7, '<B')))
            before = bytes(r.uc.mem_read(parser, r.heap-parser))
            expected = bytearray(before)
            ready = paired_cycle(panels)
            if ready is not None:
                struct.pack_into('<I', expected, 0x6bbf, ready)
            self.assertEqual(r.call(0x350b00, parser, info), int(ready is not None), case)
            self.assertEqual(bytes(r.uc.mem_read(parser, r.heap-parser)), expected, ('readiness', case))
            r.uc.mem_write(parser, before)
            selected, result = stitch_panels(panels, left_or_top=left, dimension=dimension,
                row_count=rows, vertical=vertical, flip_vertical=flip)
            expected = bytearray(before)
            p = info-parser+selected*0xecec
            expected[p+0x2164:p+0x2164+len(result.heat)] = result.heat
            struct.pack_into('<16H', expected, p+0xd828, *result.noise)
            struct.pack_into('<2B', expected, p+0xd849, *result.status)
            self.assertEqual(r.call(0x351888, parser, info), selected, case)
            self.assertEqual(bytes(r.uc.mem_read(parser, r.heap-parser)), expected, ('stitch', case))

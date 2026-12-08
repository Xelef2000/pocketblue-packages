import os
import random
import struct
import unittest

from pen_edge_samples import select_samples


class EdgeSamplesTests(unittest.TestCase):
    def test_boundaries(self):
        low = select_samples(0, 0, 29, 0, 0)
        self.assertEqual(low.tip, (4, 5))
        self.assertEqual(low.cross_tip, (3, 4, 5))
        self.assertEqual(low.ring, (3, 4, 5))
        self.assertEqual(low.far_ring, 5)
        high = select_samples(29, 0, 29, 29, 29)
        self.assertEqual(high.tip, (4, 3))
        self.assertFalse(high.low)
        with self.assertRaises(ValueError):
            select_samples(-1, 0, 29, 0, 0)

    @unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
    def test_stock_selection_block(self):
        self.check_selection_block(False)

    @unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
    def test_replacement_selection_block(self):
        self.check_selection_block(True)

    def check_selection_block(self, replacement):
        from stock_runtime import StockRuntime
        from audit_edge_samples import install_edge_sample_audit
        from unicorn import UC_HOOK_CODE, arm64_const as arm
        r = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        audit = install_edge_sample_audit(r)
        if replacement:
            from reference_edge_samples_hook import install_reference_edge_samples
            install_reference_edge_samples(r)
        # Let the audit see the boundary before stopping; emu_start's end
        # address itself is not dispatched to code hooks.
        def stop_after_audit(uc, *args):
            uc.reg_write(arm.UC_ARM64_REG_PC, 0x67302c)
            uc.emu_stop()
        r.uc.hook_add(UC_HOOK_CODE, stop_after_audit, begin=0x673028, end=0x673028)
        # Padded, uniquely labelled signals make negative/byte-wrapped reads
        # observable without pretending they are valid production windows.
        storage = r.alloc(8192)
        signals = storage + 2048
        info = r.alloc(0x300)
        output = r.alloc(2)
        sp = 0x50ff000  # StockRuntime.call's documented test stack.
        for index in range(-256, 700):
            r.write(signals + index * 8, '<d', float(index + 1000))
        rng = random.Random(0x672f28)
        for case in range(2000):
            axis = case % 2
            lower = rng.randrange(16, 40)
            upper = lower + rng.randrange(8, 50)
            antenna = rng.choice((lower, lower+1, upper-1, upper))
            tip_origin = antenna + rng.randrange(-3, 4)
            ring_origin = rng.choice((lower, lower+1, lower+3, lower+4, upper-1, upper))
            expected = select_samples(antenna, lower, upper, tip_origin, ring_origin)
            r.write(sp+0x20+axis, '<B', tip_origin)
            r.write(sp+0x18+axis, '<B', ring_origin)
            vendor = case % 4
            r.write(info+0x2b7, '<B', vendor)
            gain = struct.unpack('<f', struct.pack('<f', rng.uniform(.1, 3.)))[0]
            r.uc.reg_write(arm.UC_ARM64_REG_S8, struct.unpack('<I', struct.pack('<f', gain))[0])
            if vendor <= 2:
                r.write(r.read(0xc2e238, '<Q')[0]+0x148+vendor*8, '<f', gain)
            for index in range(64):
                r.write(sp+0xd0+index*8, '<d', float(index + 2000))
            for reg, value in ((27, axis), (23, axis), (22, antenna),
                               (11, lower), (12, upper), (24, output),
                               (20, info), (26, signals)):
                r.uc.reg_write(getattr(arm, 'UC_ARM64_REG_X'+str(reg)), value)
            r.call(0x672f28, stop_at=0x67302c)
            self.assertEqual(r.read(output+axis, '<B')[0], expected.offset, case)
            self.assertEqual(r.uc.reg_read(arm.UC_ARM64_REG_W1), expected.low, case)
            self.assertEqual(r.uc.reg_read(arm.UC_ARM64_REG_W2), expected.high, case)
            for reg, index in zip((2, 3), expected.tip):
                bits = r.uc.reg_read(getattr(arm, 'UC_ARM64_REG_D'+str(reg)))
                value = struct.unpack('<d', struct.pack('<Q', bits))[0]
                self.assertEqual(value, float(1000+axis*9+index), (case, reg))
            for reg, index in zip((0, 4, 5), expected.cross_tip):
                bits = r.uc.reg_read(getattr(arm, 'UC_ARM64_REG_D'+str(reg)))
                value = struct.unpack('<d', struct.pack('<Q', bits))[0]
                self.assertEqual(value, float(1000+(axis ^ 1)*9+index), (case, reg))
            for reg, index in zip((7, 16, 17), expected.ring):
                bits = r.uc.reg_read(getattr(arm, 'UC_ARM64_REG_D'+str(reg)))
                value = struct.unpack('<d', struct.pack('<Q', bits))[0]
                self.assertEqual(value, float(2000+axis*9+index), (case, reg))
            self.assertEqual(r.uc.reg_read(arm.UC_ARM64_REG_X12), expected.far_ring, case)
            self.assertEqual(r.uc.reg_read(arm.UC_ARM64_REG_D1),
                             struct.unpack('<Q', struct.pack('<d', gain))[0], case)
            self.assertEqual(r.uc.reg_read(arm.UC_ARM64_REG_W8) & 255, expected.offset, case)
        self.assertEqual(audit['calls'], 2000)
        self.assertEqual(audit['axes'], [1000, 1000])

import math
import os
import random
import struct
import unittest

from pen_edge_ratios import edge_ratios


class EdgeRatiosTests(unittest.TestCase):
    def test_simple_and_guards(self):
        result = edge_ratios([1., 1.], [1., 1., 1.], [1., 1., 1.], 1., 2.)
        self.assertEqual(len(result), 17)
        self.assertEqual(result[-2:], (10., 4.))
        self.assertEqual(result[0], 1.)
        with self.assertRaises(ValueError):
            edge_ratios([-1., 1.], [1.]*3, [1.]*3, 1., 1.)
        with self.assertRaises(ValueError):
            edge_ratios([1.], [1.]*3, [1.]*3, 1., 1.)

    @unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private stock oracle not supplied')
    def test_stock_arithmetic_block(self):
        from stock_runtime import StockRuntime
        from reference_edge_ratios_hook import install_reference_edge_ratios
        from unicorn import arm64_const as arm
        r = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        replacement = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        stats = install_reference_edge_ratios(replacement)
        aux, far = r.alloc(0xe00), r.alloc(8)
        self.assertEqual((aux, far), (replacement.alloc(0xe00), replacement.alloc(8)))
        rng = random.Random(0x673028)
        for case in range(2000):
            values = [rng.uniform(0.01, 1e10) for _ in range(9)]
            if case % 10 == 0:
                values = [rng.choice((0., 1., 4., 9.)) for _ in range(9)]
            tip, cross, ring, rf = values[:2], values[2:5], values[5:8], values[8]
            gain = float(struct.unpack('<f', struct.pack('<f', rng.uniform(.1, 3.)))[0])
            index = 96 if case % 2 else 113
            for runtime in (r, replacement):
                for register, value in zip((2, 3, 0, 4, 5, 7, 16, 17, 1),
                                           (*tip, *cross, *ring, gain)):
                    runtime.uc.reg_write(getattr(arm, 'UC_ARM64_REG_D'+str(register)),
                                         struct.unpack('<Q', struct.pack('<d', value))[0])
                for register, value in ((19, aux), (15, far), (12, 0), (9, index), (8, case)):
                    runtime.uc.reg_write(getattr(arm, 'UC_ARM64_REG_X'+str(register)), value)
                runtime.uc.mem_write(aux, bytes([0x5a])*0xe00)
                runtime.write(far, '<d', rf)
                runtime.call(0x673028, stop_at=0x673148)
            expected = edge_ratios(tip, cross, ring, rf, gain)
            for actual, reference in zip(r.read(aux+0x9a0+index*8, '<17d'), expected):
                if math.isnan(reference):
                    self.assertTrue(math.isnan(actual), case)
                else:
                    self.assertEqual(struct.pack('<d', actual), struct.pack('<d', reference), case)
            self.assertEqual(bytes(r.uc.mem_read(aux, 0xe00)),
                             bytes(replacement.uc.mem_read(aux, 0xe00)), case)
            for register in (arm.UC_ARM64_REG_D0, arm.UC_ARM64_REG_NZCV):
                self.assertEqual(r.uc.reg_read(register), replacement.uc.reg_read(register), case)
        self.assertEqual(stats['calls'], 2000)

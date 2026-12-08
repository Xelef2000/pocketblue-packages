import os
import random
import struct
import unittest

from pen_edge_position import edge_position, select_edge_mapping


class EdgePositionTests(unittest.TestCase):
    def test_selection_and_clamp(self):
        self.assertEqual(select_edge_mapping(True, False, 2, (2, 29)), (0, 1.))
        self.assertEqual(select_edge_mapping(True, True, 3, (2, 29)), (6, -1.))
        self.assertEqual(select_edge_mapping(False, True, 29, (2, 29)), (3, -1.))
        self.assertEqual(select_edge_mapping(False, True, 28, (2, 29)), (9, -1.))
        self.assertIsNone(select_edge_mapping(False, False, 4, (2, 29)))
        self.assertEqual(edge_position(4, -1., 0., (0., 0.)), 4.)
        self.assertEqual(edge_position(4, 1., 100., (1., 0.)), 4.600000023841858)
        with self.assertRaises(ValueError):
            select_edge_mapping(True, False, 256, (0, 29))

    @unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private stock oracle not supplied')
    def test_full_leaf_substitution(self):
        from stock_runtime import StockRuntime
        from reference_edge_position_hook import install_reference_edge_position
        from unicorn import arm64_const as arm
        stock = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        replacement = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        stats = install_reference_edge_position(replacement)
        pointers = []
        for runtime in (stock, replacement):
            obj, bounds, maps, coeffs = (runtime.alloc(n) for n in (0xe00, 16, 24, 240))
            pointers.append((obj, bounds, maps, coeffs))
            runtime.write(obj+0x248, '<Q', bounds)
            runtime.write(obj+0x838, '<2Q', maps, maps+12)
            for i in range(30):
                runtime.write(obj+0x848+i*8, '<Q', coeffs+i*8)
        self.assertEqual(*pointers)
        obj, bounds, maps, coeffs = pointers[0]
        rng = random.Random(0x67e934)
        for case in range(4000):
            low, high, axis, vendor = case & 1, (case >> 1) & 1, (case >> 2) & 1, (case >> 3) & 3
            lo, hi = sorted(rng.sample(range(256), 2))
            antenna = rng.choice((lo, hi, min(lo+1, hi), max(lo, hi-1)))
            subtype = case % 3
            ratio = rng.choice((0., .6, -.6, rng.uniform(-2., 2.)))
            mapping = bytes(rng.randrange(6) for _ in range(24))
            coefficients = [rng.uniform(-1., 1.) for _ in range(60)]
            for runtime in (stock, replacement):
                runtime.write(bounds+4, '<4B', lo, hi, lo, hi)
                runtime.uc.mem_write(maps, mapping)
                runtime.write(coeffs, '<60f', *coefficients)
                runtime.uc.reg_write(arm.UC_ARM64_REG_D0, struct.unpack('<Q', struct.pack('<d', ratio))[0])
                runtime.call(0x67e934, obj, low, high, antenna, subtype, vendor, axis)
            self.assertEqual(stock.uc.reg_read(arm.UC_ARM64_REG_D0),
                             replacement.uc.reg_read(arm.UC_ARM64_REG_D0), case)
            self.assertEqual(bytes(stock.uc.mem_read(obj, 0xe00)),
                             bytes(replacement.uc.mem_read(obj, 0xe00)), case)
        self.assertEqual(stats['calls'], 4000)

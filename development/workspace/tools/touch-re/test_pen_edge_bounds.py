import os
import random
import unittest

from pen_edge_bounds import resolve_bounds


class EdgeBoundsTests(unittest.TestCase):
    def test_lazy_paths_and_invalid(self):
        def forbidden(*args):
            self.fail('Unexpected region lookup')
        for axis, mode, count, antenna in ((0, 1, 2, 20), (1, 0, 2, 20),
                                            (1, 1, 1, 20), (1, 1, 2, 10)):
            self.assertEqual(resolve_bounds(axis, antenna, mode, count, (0, 10),
                                            forbidden, forbidden), (0, 10))
        self.assertIsNone(resolve_bounds(1, 20, 1, 2, (0, 10),
                                         lambda *args: 255, forbidden))
        self.assertEqual(resolve_bounds(1, 20, 1, 2, (0, 10),
                                         lambda *args: 1, lambda i: (11, 30)), (11, 30))
        with self.assertRaises(ValueError):
            resolve_bounds(2, 20, 1, 2, (0, 10), forbidden, forbidden)

    @unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
    def test_stock_bounds_block(self):
        self.check_bounds(False)

    @unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
    def test_replacement_bounds_block(self):
        self.check_bounds(True)

    @unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
    def test_stock_pre_gate_bounds(self):
        self.check_bounds(False, True)

    @unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
    def test_replacement_pre_gate_bounds(self):
        self.check_bounds(True, True)

    def check_bounds(self, replacement, before_gate=False):
        from stock_runtime import StockRuntime
        from unicorn import arm64_const as arm
        r = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        if replacement:
            from reference_edge_bounds_hook import install_reference_edge_bounds
            install_reference_edge_bounds(r, before_gate)
        obj, bounds, topology = r.alloc(0x260), r.alloc(2048), r.alloc(512)
        antennas = r.alloc(2)
        r.write(obj+0x248, '<Q', bounds)
        r.write(r.read(0xc2e258, '<Q')[0], '<2H', 256, 256)
        r.write(r.read(0xc2e970, '<Q')[0], '<2Q', topology, topology+256)
        rng = random.Random(0x672ecc)
        for case in range(2000):
            axis = case % 2
            antenna = rng.randrange(256)
            mode = rng.choice((0, 1, 1, 2))
            count = rng.choice((0, 1, 2, 2, 3))
            default = tuple(sorted((rng.randrange(100), rng.randrange(100))))
            selected_region = rng.choice((0, 1, 2, 255))
            selected_bounds = tuple(sorted((rng.randrange(256), rng.randrange(256))))
            # Region zero's y bounds alias the default y pair.
            if selected_region == 0 and axis == 1:
                selected_bounds = default
            r.write(bounds+selected_region*8+6, '<2B', *selected_bounds)
            r.write(bounds+4+axis*2, '<2B', *default)
            r.write(topology+axis*256+antenna, '<B', selected_region)
            r.write(obj+0x254, '<I', mode)
            r.write(obj+0x240, '<I', count)
            expected = resolve_bounds(axis, antenna, mode, count, default,
                                      lambda *args: selected_region,
                                      lambda region: selected_bounds)
            for reg, value in ((8, bounds), (21, obj), (27, axis), (22, antenna)):
                r.uc.reg_write(getattr(arm, 'UC_ARM64_REG_X'+str(reg)), value)
            if before_gate:
                r.write(antennas+axis, '<B', antenna)
                r.uc.reg_write(arm.UC_ARM64_REG_X28, antennas)
                r.uc.reg_write(arm.UC_ARM64_REG_X9, axis)
            stop = ((0x673170 if expected is None else 0x672e80) if before_gate
                    else (0x6733f4 if expected is None else 0x672f28))
            r.call(0x672e18 if before_gate else 0x672ecc, stop_at=stop)
            if before_gate:
                self.assertEqual(r.uc.reg_read(arm.UC_ARM64_REG_X27), axis)
                self.assertEqual(r.uc.reg_read(arm.UC_ARM64_REG_W22), antenna)
            if expected is not None:
                regs = ((arm.UC_ARM64_REG_W10, arm.UC_ARM64_REG_W9) if before_gate
                        else (arm.UC_ARM64_REG_W11, arm.UC_ARM64_REG_W12))
                self.assertEqual(tuple(r.uc.reg_read(reg) for reg in regs), expected, case)
                if before_gate:
                    self.assertEqual(r.uc.reg_read(arm.UC_ARM64_REG_X8), bounds)

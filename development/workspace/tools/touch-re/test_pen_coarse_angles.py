import math
import os
import random
import struct
import unittest
from pen_coarse_angles import coarse_angles


class CoarseAnglesTests(unittest.TestCase):
    def test_cap_and_zero(self):
        self.assertEqual(coarse_angles(100., 100., (1., 1.), 1.)[0], 80.)
        self.assertEqual(coarse_angles(0., 0., (1., 1.), 0.), (0., -0.))

    def test_guard(self):
        with self.assertRaises(ValueError):
            coarse_angles(0., 0., (1., 1.), -1.)


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private stock oracle not supplied')
class StockCoarseAnglesTests(unittest.TestCase):
    def test_differential(self):
        from stock_runtime import StockRuntime
        from reference_coarse_angles_hook import install_reference_coarse_angles
        from unicorn import arm64_const as arm
        stock = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        replacement = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        stats = install_reference_coarse_angles(replacement)
        obj, cfg, aux = (stock.alloc(n) for n in (0x120, 0x80, 0xd00))
        self.assertEqual(tuple(replacement.alloc(n) for n in (0x120, 0x80, 0xd00)), (obj, cfg, aux))

        def atan2(*unused):
            args = [struct.unpack('<d', struct.pack('<Q', stock.uc.reg_read(reg)))[0]
                    for reg in (arm.UC_ARM64_REG_D0, arm.UC_ARM64_REG_D1)]
            stock.uc.reg_write(arm.UC_ARM64_REG_D0, struct.unpack('<Q', struct.pack('<d', math.atan2(*args)))[0])
        stock.callbacks['atan2'] = atan2
        rng = random.Random(0x672c00)
        for case in range(6000):
            x, y = (rng.uniform(-2., 2.) for _ in range(2))
            if case % 3 == 0:
                x = rng.choice((0., -0., 1e-5, -1e-5, .0001, -.0001, 1e-3, -1e-3))
            stock.write(obj + 0x108, '<Q', cfg)
            stock.write(obj + 0x18, '<f', rng.uniform(0., 3.))
            stock.write(cfg + 0x58, '<ff', rng.uniform(.01, 3.), rng.uniform(.01, 3.))
            stock.write(aux + 0xbb8, '<d', x)
            stock.write(aux + 0xc28, '<d', y)
            for ptr, n in ((obj, 0x120), (cfg, 0x80), (aux, 0xd00)):
                replacement.uc.mem_write(ptr, bytes(stock.uc.mem_read(ptr, n)))
            stock.call(0x672c00, obj, aux)
            replacement.call(0x672c00, obj, aux)
            for ptr, n in ((obj, 0x120), (cfg, 0x80), (aux, 0xd00)):
                self.assertEqual(bytes(stock.uc.mem_read(ptr, n)), bytes(replacement.uc.mem_read(ptr, n)), (case, x, y))
        self.assertEqual(stats['calls'], 6000)

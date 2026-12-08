import os
import random
import struct
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
class MatchLimitOracleTests(unittest.TestCase):
    def test_whole_object_and_boundaries(self):
        from stock_runtime import StockRuntime
        from unicorn import arm64_const as arm
        from reference_touch_match_limit_hook import calculate
        r = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        obj, matching, pixel, bounds = [r.alloc(n) for n in (0x200, 0x80, 0x40, 0x40)]
        r.write(0xd2e3d0, '<Q', matching)
        r.write(0xd2e3f0, '<Q', pixel)
        rng = random.Random(2026110806)
        seen = set()
        for i in range(10000):
            if i % 16 == 0:
                r.uc.mem_write(obj, rng.randbytes(0x200))
            r.write(obj+0x1a0, '<Q', bounds)
            r.write(bounds+0x18, '<2f', 100., 100.)
            for offset in (0x40, 0x50, 0x44, 0x2c, 0x28, 0x24, 0x1c, 0x20, 0x30):
                r.write(matching+offset, '<f', rng.uniform(-5., 30.))
            for j in range(4):
                r.write(matching+8+j*2, '<2B', 10+j*20, rng.randrange(40))
            r.write(matching+0x54, '<H', rng.randrange(120))
            r.write(matching+0x56, '<B', rng.randrange(60))
            r.write(matching+0x5b, '<B', rng.choice([0, 1, 20, 240, 241, 255]))
            r.write(pixel+0x1c, '<f', rng.uniform(-5., 30.))
            r.write(pixel+0x2c, '<B', rng.choice([0, 1, 3, 255]))
            r.write(0xd2e3c0, '<B', rng.randrange(3))
            for offset in (0x7c, 0x58, 0x5c, 0x4c, 0x28, 0x2c, 0x100):
                r.write(obj+offset, '<f', rng.choice([0., 9., 10., 30., 50., 70., 100., rng.uniform(-10., 150.)]))
            for offset in (0x107, 0x10d):
                r.write(obj+offset, '<B', rng.randrange(5))
            r.write(obj+0xd4, '<I', rng.randrange(6))
            r.write(obj+0x150, '<I', rng.choice([0, 1, 15, 20, 240, 255, 0xffffffff]))
            args = [struct.unpack('<f', struct.pack('<f', rng.uniform(-20., 20.)))[0] for _ in range(2)]
            source = rng.randrange(3)
            before = bytes(r.uc.mem_read(obj, 0x200))
            seen.update(calculate(r, obj, *args, source))
            expected = bytes(r.uc.mem_read(obj, 0x200))
            r.uc.mem_write(obj, before)
            for reg, value in zip((arm.UC_ARM64_REG_S0, arm.UC_ARM64_REG_S1), args):
                r.uc.reg_write(reg, struct.unpack('<I', struct.pack('<f', value))[0])
            r.call(0x5c8dec, obj, source)
            self.assertEqual(bytes(r.uc.mem_read(obj, 0x200)), expected, i)
        self.assertEqual(seen, {*(f'bucket-{i}' for i in range(5)), 'separation', 'new',
                               'stationary', 'error', 'speed', 'noise', 'edge', 'minimum', 'maximum'})

import os
import random
import struct
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
class VelocityOracleTests(unittest.TestCase):
    def setUp(self):
        from stock_runtime import StockRuntime
        self.r = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        self.rng = random.Random(2026110808)

    def test_root_and_distance(self):
        from touch_velocity import approximate_root, distance
        from reference_touch_velocity_hook import put_float
        from unicorn import arm64_const as arm
        r, rng = self.r, self.rng
        a, b = r.alloc(8), r.alloc(8)
        for i in range(6000):
            # Includes subnormals and exact zero, with no overflowing intermediates.
            value = struct.unpack('<f', struct.pack('<I', rng.randrange(0, 0x60000000)))[0] if i else 0.
            put_float(r.uc, arm.UC_ARM64_REG_S0, value)
            r.call(0x2eef50)
            self.assertEqual(r.uc.reg_read(arm.UC_ARM64_REG_S0),
                             struct.unpack('<I', struct.pack('<f', approximate_root(value)))[0], i)
            first, second = [tuple(struct.unpack('<2f', struct.pack('<2f', *[rng.uniform(-3000, 3000) for _ in range(2)]))) for _ in range(2)]
            r.write(a, '<2f', *first)
            r.write(b, '<2f', *second)
            r.call(0x2eeff8, a, b)
            r.call(0x2eef50)
            self.assertEqual(r.uc.reg_read(arm.UC_ARM64_REG_S0),
                             struct.unpack('<I', struct.pack('<f', distance(first, second)))[0], i)

    def test_leaf_and_inline_motion(self):
        from reference_touch_velocity_hook import calculate_error, calculate_speed, inline_calculate, put_float
        from unicorn import arm64_const as arm
        r, rng = self.r, self.rng
        obj, frame, output = r.alloc(0x200), r.alloc(0x40), r.alloc(8)
        for kind in ('error', 'speed', 'inline'):
            for i in range(4000):
                r.uc.mem_write(obj, rng.randbytes(0x200))
                for off in (0x20, 0x24, 0x28, 0x2c, 0x38, 0x3c, 0xf4):
                    r.write(obj+off, '<f', rng.choice([0., -0., rng.uniform(-300, 300)]))
                status = rng.randrange(5)
                r.write(obj+0xd4, '<I', status)
                r.write(obj+0x144, '<f', rng.uniform(0, 100))
                interval = struct.unpack('<f', struct.pack('<f', rng.uniform(.1, 30)))[0]
                r.write(frame+0x24, '<f', interval)
                incoming = float(rng.randrange(50))
                r.write(output, '<2f', -1., incoming)
                before = bytes(r.uc.mem_read(obj, 0x200))
                if kind == 'error':
                    expected_extra = struct.pack('<2f', *calculate_error(r, obj, incoming))
                elif kind == 'speed':
                    expected_extra = struct.pack('<f', calculate_speed(r, obj, interval))
                else:
                    put_float(r.uc, arm.UC_ARM64_REG_S8, 0.)
                    inline_calculate(r, obj, frame)
                    regs = (arm.UC_ARM64_REG_S8, arm.UC_ARM64_REG_S9, arm.UC_ARM64_REG_S0, arm.UC_ARM64_REG_X8)
                    expected_regs = [r.uc.reg_read(reg) for reg in regs]
                expected = bytes(r.uc.mem_read(obj, 0x200))
                r.uc.mem_write(obj, before)
                put_float(r.uc, arm.UC_ARM64_REG_S0, interval)
                if kind == 'error':
                    r.call(0x5c8414, obj, output, output+4)
                    self.assertEqual(bytes(r.uc.mem_read(output, 8)), expected_extra, (kind, i))
                elif kind == 'speed':
                    r.call(0x5c847c, obj, output)
                    self.assertEqual(bytes(r.uc.mem_read(output, 4)), expected_extra, (kind, i))
                else:
                    r.uc.reg_write(arm.UC_ARM64_REG_X19, obj)
                    r.uc.reg_write(arm.UC_ARM64_REG_X21, frame)
                    r.uc.reg_write(arm.UC_ARM64_REG_NZCV, 0x60000000 if status == 1 else 0)
                    put_float(r.uc, arm.UC_ARM64_REG_S8, 0.)
                    put_float(r.uc, arm.UC_ARM64_REG_S11, 0.)
                    r.call(0x5c75cc, stop_at=0x5c763c)
                    self.assertEqual([r.uc.reg_read(reg) for reg in regs], expected_regs, (kind, i))
                self.assertEqual(bytes(r.uc.mem_read(obj, 0x200)), expected, (kind, i))

    def test_reported_stateful_whole_object(self):
        from reference_touch_velocity_hook import calculate_reported, put_float
        from unicorn import arm64_const as arm
        r, rng = self.r, self.rng
        obj, matching, prediction, bounds = [r.alloc(n) for n in (0x200, 0x80, 0x40, 0x40)]
        r.write(0xd2e3d0, '<Q', matching)
        r.write(0xd2e3f8, '<Q', prediction)
        r.write(0xd2a110, '<Q', 1)
        seen = set()
        for i in range(10000):
            if i % 16 == 0:
                r.uc.mem_write(obj, rng.randbytes(0x200))
                for off in (0x18, 0x1c, 0x20, 0x24, 0x58, 0x5c):
                    r.write(obj+off, '<f', rng.uniform(-120, 220))
            r.write(obj+0x1a0, '<Q', bounds)
            r.write(bounds+0x18, '<2f', 100., 200.)
            r.write(obj+0x38, '<2f', *[rng.choice([0., -0., 100., 200., rng.uniform(-120, 220)]) for _ in range(2)])
            r.write(obj+0xd4, '<I', rng.randrange(5))
            r.write(obj+0x10c, '<B', rng.choice([0, 1, 253, 254, 255]))
            r.write(obj+0x60, '<4f', *[rng.uniform(-.5, 1.5) for _ in range(4)])
            r.write(0xd2a100, '<I', rng.randrange(3))
            r.write(0xd2e3c0, '<B', rng.randrange(3))
            for off in (0x28, 0x2c):
                r.write(matching+off, '<f', rng.uniform(0., 300))
            r.write(matching+0x34, '<f', rng.uniform(0., 2.))
            r.write(prediction+8, '<f', rng.choice([0., 10., 100.]))
            interval = struct.unpack('<f', struct.pack('<f', rng.uniform(.1, 30)))[0]
            before = bytes(r.uc.mem_read(obj, 0x200))
            seen.update(calculate_reported(r, obj, interval))
            expected = bytes(r.uc.mem_read(obj, 0x200))
            r.uc.mem_write(obj, before)
            put_float(r.uc, arm.UC_ARM64_REG_S0, interval)
            r.call(0x5c8748, obj)
            self.assertEqual(bytes(r.uc.mem_read(obj, 0x200)), expected, i)
        self.assertEqual(seen, {'edge-source', 'noise', 'initial-moving', 'initial-stationary',
                                'direct', 'filtered', 'lower-clip', 'upper-clip'})

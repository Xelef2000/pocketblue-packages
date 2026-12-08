import os
import random
import struct
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
class BackwardGatesOracleTests(unittest.TestCase):
    def test_threshold_and_direction(self):
        from stock_runtime import StockRuntime
        from reference_touch_backward_gates_hook import threshold, direction
        from reference_touch_velocity_hook import get_float
        from unicorn import arm64_const as arm
        r = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        obj, cfg, frame, managers, manager = [r.alloc(n) for n in (0x200, 0x40, 16, 16, 0x3400)]
        r.write(0xd2e3f0, '<Q', cfg)
        r.write(0xd2e270, '<Q', managers)
        r.write(managers, '<2Q', manager, manager)
        rng = random.Random(2026110815)
        seen = set()
        for i in range(12000):
            r.uc.mem_write(obj, rng.randbytes(0x200))
            r.write(obj+0x198, '<I', rng.randrange(2))
            r.write(cfg+4, '<3f', *[rng.uniform(0, 20) for _ in range(3)])
            r.write(cfg+0x20, '<f', rng.choice([0., .1, 1., rng.uniform(0, 10)]))
            r.write(cfg+0x14, '<2f', rng.choice([0., 1., 2., 10.]), rng.choice([0., 2., 10., 30.]))
            r.write(frame, '<4B', rng.randrange(3), 0, 0, rng.randrange(3))
            r.write(manager+0x488+0x2eaf, '<B', rng.choice([0, 1, 2, 3, 255]))
            for off in (0x141, 0x142, 0x157, 0x1c1):
                r.write(obj+off, '<B', rng.choice([0, 1, 2, 255]))
            for off in (0x28, 0x30, 0x38):
                r.write(obj+off, '<2f', *[rng.choice([0., -0., 1., 2., 10., rng.uniform(-20, 20)]) for _ in range(2)])
            r.write(obj+0x10e, '<B', rng.randrange(256))
            before = bytes(r.uc.mem_read(obj, 0x200))
            expected, _ = threshold(r, obj, frame)
            r.call(0x5ca0a0, obj, frame)
            self.assertEqual(struct.pack('<f', get_float(r.uc, arm.UC_ARM64_REG_S0)), struct.pack('<f', expected), i)
            expected = direction(r, obj)
            self.assertEqual(r.call(0x5ca194, obj) & 255, expected, i)
            seen.add(expected)
            self.assertEqual(bytes(r.uc.mem_read(obj, 0x200)), before, i)
        self.assertEqual(seen, {0, 1, 2, 4, 8})

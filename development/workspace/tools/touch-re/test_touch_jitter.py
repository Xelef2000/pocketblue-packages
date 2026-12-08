import os
import random
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
class JitterOracleTests(unittest.TestCase):
    def test_whole_object_state_sequences(self):
        from stock_runtime import StockRuntime
        from unicorn import arm64_const as arm
        from reference_touch_jitter_hook import calculate, FIELDS
        r = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        obj, cfg, flags = r.alloc(0x200), r.alloc(0xb0), r.alloc(8)
        r.write(0xd2e3d8, '<Q', cfg)
        rng = random.Random(2026110807)
        transitions = set()
        for i in range(12000):
            if i % 24 == 0:
                r.uc.mem_write(obj, rng.randbytes(0x200))
                for key, (offset, fmt) in FIELDS.items():
                    value = rng.uniform(-5., 5.) if fmt == 'f' else rng.randrange(4)
                    r.write(obj+offset, '<'+fmt, value)
                r.write(obj+0xe8, '<I', rng.choice([0, 7, 8, 9, 0xffffffff]))
                r.write(obj+0xf2, '<H', rng.choice([0, 1, 65535]))
            r.write(obj+0x1b0, '<Q', flags)
            r.write(flags, '<2B', rng.randrange(3), rng.randrange(3))
            for offset in (0xc, 0x2c, 0x58, 0x78):
                r.write(cfg+offset, '<6f', *(rng.uniform(0., 4.) for _ in range(6)))
            r.write(cfg+0x98, '<f', rng.uniform(0., 2.))
            r.write(cfg+0x9c, '<B', rng.choice([0, 1, 2, 3, 255]))
            x, y = r.read(obj, '<2f')
            r.write(obj+0x160, '<2f', x+rng.uniform(-4., 4.), y+rng.uniform(-4., 4.))
            region, source = rng.randrange(2), rng.randrange(3)
            before = bytes(r.uc.mem_read(obj, 0x200))
            old, new, _, _ = calculate(r, obj, region, source)
            transitions.add((old, new))
            expected = bytes(r.uc.mem_read(obj, 0x200))
            r.uc.mem_write(obj, before)
            r.uc.reg_write(arm.UC_ARM64_REG_X19, obj)
            r.uc.reg_write(arm.UC_ARM64_REG_X21, 0xd2e3d8)
            r.uc.reg_write(arm.UC_ARM64_REG_X22, cfg+0xc)
            r.uc.reg_write(arm.UC_ARM64_REG_W20, source)
            r.call(0x5c90f4, region, stop_at=0x5c93fc)
            self.assertEqual(bytes(r.uc.mem_read(obj, 0x200)), expected, (i, old, new))
        self.assertTrue({(0, 1), (0, 2), (1, 2), (2, 3), (3, 1), (3, 2)} <= transitions)

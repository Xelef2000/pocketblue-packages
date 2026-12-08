import os
import random
import unittest
from touch_track_filter_selection import separation_status, iir_parameters


class SelectionTests(unittest.TestCase):
    def test_hysteresis(self):
        self.assertEqual(separation_status(1, 1, 3, 1, 3), (1, 2))
        self.assertEqual(separation_status(1, 2, 3, 1, 3), (3, 0))
        self.assertEqual(separation_status(3, 8, 3, 1, 3), (3, 0))
        self.assertEqual(separation_status(1, 255, 3, 1, 3), (1, 0))

    def test_decay(self):
        self.assertEqual(iir_parameters(1, .25, (5., 5.), 1, 0, 1, 1., .75, .5), (0, -.25))
        self.assertEqual(iir_parameters(0, 0., (1., -1.), 3, 0, 1, 1., .75, .5), (1, .75))


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
class SelectionOracleTests(unittest.TestCase):
    def test_whole_object_sequences(self):
        from stock_runtime import StockRuntime
        from unicorn import arm64_const as arm
        from reference_touch_track_filter_selection_hook import calculate
        r = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        obj, report, matching, cfg = r.alloc(0x200), r.alloc(0x40), r.alloc(0x80), r.alloc(16)
        r.write(0xd2e3d0, '<Q', matching)
        r.write(0xd2e420, '<Q', cfg)
        rng = random.Random(2026110805)
        for name, address in [('separation', 0x5c8604), ('iir_parameters', 0x5c86a4)]:
            for i in range(6000):
                if i % 16 == 0:
                    r.uc.mem_write(obj, rng.randbytes(0x200))
                    r.write(obj+0x107, '<B', rng.randrange(5))
                    r.write(obj+0x15a, '<B', rng.randrange(3))
                    r.write(obj+0x15c, '<f', rng.uniform(-1., 1.))
                r.uc.mem_write(report, rng.randbytes(0x40))
                r.write(report+0x26, '<B', rng.randrange(5))
                r.write(report+0x2e, '<B', rng.randrange(3))
                r.write(matching+0x58, '<B', rng.choice([0, 1, 2, 5, 255]))
                r.write(obj+0x58, '<2f', rng.uniform(-3., 3.), rng.uniform(-3., 3.))
                r.write(0xd2e3c0, '<B', rng.randrange(3))
                r.write(cfg, '<3fB', rng.uniform(0., 4.), rng.uniform(-1., 1.), rng.uniform(-.1, .5), rng.randrange(3))
                before = bytes(r.uc.mem_read(obj, 0x200))
                calculate(r, name, obj, report)
                expected = bytes(r.uc.mem_read(obj, 0x200))
                r.uc.mem_write(obj, before)
                r.call(address, obj, report)
                self.assertEqual(bytes(r.uc.mem_read(obj, 0x200)), expected, (name, i))

                r.uc.mem_write(obj, before)
                r.uc.reg_write(arm.UC_ARM64_REG_X19, obj)
                r.uc.reg_write(arm.UC_ARM64_REG_X20, report)
                r.uc.reg_write(arm.UC_ARM64_REG_W8, r.read(obj+0x107, '<B')[0])
                start, end = (0x5c76cc, 0x5c7778) if name == 'separation' else (0x5c77ac, 0x5c7848)
                r.call(start, stop_at=end)
                self.assertEqual(bytes(r.uc.mem_read(obj, 0x200)), expected, ('inline', name, i))
                if name == 'separation':
                    self.assertEqual(r.uc.reg_read(arm.UC_ARM64_REG_W8), r.read(obj+0x107, '<B')[0])

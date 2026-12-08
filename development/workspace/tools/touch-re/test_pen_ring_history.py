import os
import random
import struct
import unittest
from pen_ring_history import RingHistory


class RingHistoryTests(unittest.TestCase):
    def test_lifecycle(self):
        s = RingHistory()
        self.assertFalse(s.valid_history())
        s.set_history(.2, -.3)
        s.start()
        for _ in range(39):
            self.assertEqual(s.get_history(), (.2, -.3))
        self.assertEqual(s.get_history(), (3., 3.))
        self.assertTrue(s.force_centroids())
        s.set_history(.1, .2)
        self.assertEqual(s.recovery, 10)
        for _ in range(10):
            s.set_history(.1, .2)
        self.assertFalse(s.during_corruption())

    def test_bounds_and_wrap(self):
        with self.assertRaises(ValueError):
            RingHistory(remaining=-1)
        s = RingHistory()
        s.get_history()
        self.assertEqual(s.remaining, 0xffffffff)


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private stock library not supplied')
class StockRingHistoryTests(unittest.TestCase):
    def test_differential_state_machine(self):
        from stock_runtime import StockRuntime
        from reference_ring_history_hook import install_reference_ring_history
        from unicorn import arm64_const as arm
        r = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        candidate = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        stats = install_reference_ring_history(candidate)
        obj = r.alloc(32)
        self.assertEqual(candidate.alloc(32), obj)
        rng = random.Random(663830)
        methods = [('reset', 0x663768), ('use_history', 0x663800),
                   ('force_centroids', 0x663810), ('get_history', 0x663830),
                   ('during_corruption', 0x663868), ('set_history', 0x6638a0),
                   ('start', 0x6638e0), ('valid_history', 0x663908),
                   ('missing_signal', 0x663930)]
        for i in range(12000):
            if i % 40 == 0:
                s = RingHistory(rng.choice((3., 0., -.5, 1.2)),
                                rng.choice((3., 0., -.5, 1.2)),
                                rng.choice((0, 1, 2, 40, 0xffffffff)),
                                rng.choice((0, 1, 10, 0xffffffff)),
                                rng.choice((0, 1, 255)))
            r.write(obj, '<2dIIB', s.x, s.y, s.remaining, s.recovery, s.force)
            candidate.write(obj, '<2dIIB', s.x, s.y, s.remaining, s.recovery, s.force)
            name, entry = rng.choice(methods)
            if name == 'set_history':
                xy = (rng.uniform(-5, 5), rng.uniform(-5, 5))
                for reg, value in zip((arm.UC_ARM64_REG_D0, arm.UC_ARM64_REG_D1), xy):
                    r.uc.reg_write(reg, struct.unpack('<Q', struct.pack('<d', value))[0])
                    candidate.uc.reg_write(reg, struct.unpack('<Q', struct.pack('<d', value))[0])
                expected = s.set_history(*xy)
            else:
                expected = getattr(s, name)()
            actual = r.call(entry, obj)
            replaced = candidate.call(entry, obj)
            self.assertEqual(bytes(candidate.uc.mem_read(obj, 25)), bytes(r.uc.mem_read(obj, 25)))
            self.assertEqual(bytes(r.uc.mem_read(obj, 25)),
                             struct.pack('<2dIIB', s.x, s.y, s.remaining, s.recovery, s.force),
                             (i, name))
            if isinstance(expected, bool):
                self.assertEqual(actual, int(expected), (i, name))
                self.assertEqual(replaced, actual)
            elif name == 'get_history':
                self.assertEqual(actual, obj)
                self.assertEqual(replaced, actual)
                self.assertEqual(r.read(actual, '<2d'), expected)
        self.assertEqual(stats['calls'], 12000)
        self.assertTrue(all(stats['methods'].values()))

import os
import random
import unittest
from touch_track_lifecycle import irregular_history, set_status


class LifecycleTests(unittest.TestCase):
    def test_history_wrap_and_reset(self):
        self.assertEqual(irregular_history(255, 1, 0, 1, 0), (0, 0))
        self.assertEqual(irregular_history(17, 1, 1, 1, 0), (0, 17))
        self.assertEqual(irregular_history(17, 2, 0, 0, 0), (0, 17))

    def test_locked_status_and_counter_wrap(self):
        s = dict(mode=2, streak=255, source_flag=0, statistics=0xffffffff)
        self.assertEqual(set_status(s, 2, 1), {})
        self.assertEqual(set_status(s, 3, 1), dict(status=3, streak=0))
        self.assertEqual(set_status(s, 5, 1), dict(status=5, streak=0, statistics=0))


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
class LifecycleOracleTests(unittest.TestCase):
    def test_random_closure_whole_object(self):
        from stock_runtime import StockRuntime
        from reference_touch_track_lifecycle_hook import calculate, write_state
        r = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        obj, frame, bounds = r.alloc(0x200), r.alloc(0x40), r.alloc(0x40)
        small, matching, prediction, fast = [r.alloc(0x80) for _ in range(4)]
        for address, pointer in zip((0xd2e3c8, 0xd2e3d0, 0xd2e3f8, 0xd2e418),
                                    (small, matching, prediction, fast)):
            r.write(address, '<Q', pointer)
        r.write(0xd2a110, '<B', 1)
        rng = random.Random(2026110802)
        reasons = set()
        for i in range(12000):
            r.uc.mem_write(obj, rng.randbytes(0x200))
            r.uc.mem_write(frame, rng.randbytes(0x40))
            r.write(obj+0x1a0, '<Q', bounds)
            r.write(bounds+0x18, '<2f', 100., 100.)
            write_state(r, obj, dict(x=rng.choice([-1., 0., 20., 100., 101.]),
                y=rng.choice([-1., 0., 30., 100., 101.]), velocity=rng.uniform(0., 10.),
                status=rng.randrange(7), streak=rng.randrange(256), age=rng.randrange(10),
                radius=rng.uniform(0., 10.), missed=rng.choice([0, 1, 2, 3, 6, 7, 9, 10, 255]),
                match=rng.choice([0, 1, 255]), small=rng.randrange(3), mode=rng.randrange(4),
                history=rng.randrange(2), elapsed=rng.uniform(0., 10.), source_flag=rng.randrange(2),
                special=rng.randrange(2), statistics=rng.choice([0, 20, 0xffffffff])))
            r.write(frame, '<B', rng.randrange(3))
            r.write(frame+0x24, '<f', rng.uniform(0., 2.))
            r.write(frame+0x28, '<B', rng.randrange(3))
            r.write(0xd2a100, '<I', rng.randrange(3))
            r.write(0xd2e3c0, '<B', rng.randrange(3))
            r.write(small+5, '<B', rng.randrange(12))
            r.write(small+8, '<B', rng.randrange(12))
            r.write(prediction+12, '<B', rng.randrange(12))
            r.write(fast+4, '<f', rng.uniform(0., 10.))
            r.write(fast+8, '<B', rng.randrange(12))
            r.write(matching+0x48, '<f', rng.uniform(0., 3.))
            count = rng.randrange(4)
            before = bytes(r.uc.mem_read(obj, 0x200))
            closed, reason = calculate(r, obj, frame, count)
            reasons.add(reason)
            expected = bytes(r.uc.mem_read(obj, 0x200))
            r.uc.mem_write(obj, before)
            result = r.call(0x5ca864, obj, frame, count)
            self.assertEqual(result, int(closed), (i, reason))
            self.assertEqual(bytes(r.uc.mem_read(obj, 0x200)), expected, (i, reason))
        self.assertEqual(reasons, {'state-one', 'special', 'source-grace', 'small', 'noise',
                                  'fast', 'matched', 'history', 'close'})

    def test_status_and_history_whole_memory(self):
        from stock_runtime import StockRuntime
        from reference_touch_track_lifecycle_hook import read_state, write_state
        r = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        obj, frame = r.alloc(0x2ec0), r.alloc(0xb780)
        r.write(0xd2a110, '<B', 1)
        rng = random.Random(2026110803)
        for i in range(3000):
            r.uc.mem_write(obj, rng.randbytes(0x2ec0))
            r.write(obj+0x10d, '<B', rng.randrange(4))
            r.write(obj+0x14c, '<I', rng.randrange(2))
            previous, status = rng.randrange(3), rng.randrange(7)
            r.write(0xd2a100, '<I', previous)
            before = bytes(r.uc.mem_read(obj, 0x2ec0))
            write_state(r, obj, set_status(read_state(r, obj), status, previous))
            expected = bytes(r.uc.mem_read(obj, 0x2ec0))
            r.uc.mem_write(obj, before)
            r.call(0x5c96f4, obj, status)
            self.assertEqual(bytes(r.uc.mem_read(obj, 0x2ec0)), expected, i)
            flags = [rng.randrange(3) for _ in range(3)]
            event = rng.randrange(3)
            for offset, flag in zip((0xb75d, 0xaf80, 0xaf84), flags):
                r.write(frame+offset, '<B', flag)
            expected = bytearray(r.uc.mem_read(obj, 0x2ec0))
            expected[0x2eae:0x2eb0] = bytes(irregular_history(expected[0x2eae], event, *flags))
            r.call(0x5c1984, obj, frame, event)
            self.assertEqual(bytes(r.uc.mem_read(obj, 0x2ec0)), bytes(expected), i)

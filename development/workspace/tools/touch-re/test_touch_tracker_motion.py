import os
import random
import unittest
from touch_tracker_store import TrackerStore
from touch_tracker_motion import motion_prefix
from oracle_touch_tracker_motion import profile_from_native


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
class TrackerMotionOracleTests(unittest.TestCase):
    def test_complete_prefix_before_history_preparation(self):
        from stock_runtime import StockRuntime
        r = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        obj, report, frame, small, smooth, velocity, matching, prediction, iir, bounds = [r.alloc(n)
            for n in (0x1f0, 64, 64, 16, 16, 16, 128, 32, 16, 64)]
        for pointer, value in ((0xd2e3c8, small), (0xd2e408, smooth), (0xd2e3e8, velocity),
                              (0xd2e3d0, matching), (0xd2e3f8, prediction), (0xd2e420, iir)):
            r.write(pointer, '<Q', value)
        r.write(r.symbol('_ZGVZN25TouchProcessingSharedData8InstanceEvE8instance'), '<B', 1)
        shared = r.symbol('_ZZN25TouchProcessingSharedData8InstanceEvE8instance')
        rng = random.Random(20261108147)
        for case in range(3000):
            r.uc.mem_write(obj, rng.randbytes(0x1f0))
            r.uc.mem_write(report, rng.randbytes(52))
            for offset in (0x18, 0x20, 0x28, 0x30, 0x38, 0x50, 0x58, 0x60, 0x68, 0x80):
                r.write(obj+offset, '<2f', rng.uniform(-10, 120), rng.uniform(-10, 120))
            for offset in (0xf4, 0x100, 0x144, 0x15c):
                r.write(obj+offset, '<f', rng.choice((0., 0.25, 1., 5.)))
            r.write(obj+0x1d8, '<4f', 0., 0., 100., 120.)
            r.write(obj+0xd4, '<I', rng.randrange(6))
            r.write(obj+0x107, '<B', rng.randrange(5))
            r.write(obj+0x15a, '<B', rng.randrange(3))
            r.write(obj+0x1a0, '<Q', bounds)
            r.write(bounds+0x18, '<2f', 100., 120.)
            r.write(report, '<4f', rng.uniform(0, 100), rng.uniform(0, 120), 15., 20.)
            r.write(report+0x18, '<4H', 0, 1, 10, 15)
            r.write(report+0x26, '<B', rng.randrange(5))
            r.write(report+0x2e, '<B', rng.randrange(3))
            r.write(report+0x30, '<B', rng.randrange(3))
            r.write(frame, '<B', rng.randrange(3))
            r.write(frame+0x24, '<f', rng.choice((0.01, 0.5, 1.)))
            r.write(small+4, '<6B', *(rng.randrange(10) for _ in range(6)))
            r.write(smooth, '<fB', rng.choice((0., 0.25, 1.)), rng.randrange(3))
            r.write(velocity+8, '<H', rng.randrange(1, 512))
            r.write(0xd2e430, '<Q', case % 2)
            r.write(0xd2e428, '<H', rng.randrange(256))
            r.write(matching+0x58, '<B', rng.randrange(10))
            r.write(matching+0x28, '<2f', rng.choice((0., 1., 10.)), rng.choice((0., 1., 10.)))
            r.write(matching+0x34, '<f', rng.choice((0., 0.5, 1.)))
            r.write(prediction+8, '<f', rng.choice((0., 1., 10.)))
            r.write(iir, '<3fB', 5., 0.5, 0.25, rng.randrange(3))
            r.write(0xd2e3c0, '<B', rng.randrange(3))
            r.write(shared+0x20, '<I', rng.randrange(3))
            store = TrackerStore()
            store.records[0] = bytes(r.uc.mem_read(obj, 0x1f0))
            expected, _, _, _ = motion_prefix(store, 0, bytes(r.uc.mem_read(report, 52)),
                profile=profile_from_native(r, obj, report, frame), interval=r.read(frame+0x24, '<f')[0])
            r.call(0x5c73e0, obj, report, frame, stop_at=0x5c7854)
            actual = bytes(r.uc.mem_read(obj, 0x1f0))
            self.assertEqual(actual, store.records[0], case)
            self.assertEqual(bytes(r.uc.mem_read(report, 52)), expected, case)

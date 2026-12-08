import os
import random
import struct
import unittest
from touch_tracker_store import TrackerStore
from touch_tracker_history import TrackerHistoryProfile, prepare_history


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
class TrackerHistoryOracleTests(unittest.TestCase):
    def test_complete_preparation_with_owned_history(self):
        from stock_runtime import StockRuntime
        r = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        obj, cfg, jitter, frame, bounds, managers, manager, mapping, block = [r.alloc(n)
            for n in (0x1f0, 64, 64, 16, 64, 8, 0x3400, 16, 4096)]
        r.write(0xd2e3f0, '<Q', cfg)
        r.write(0xd2e3d8, '<Q', jitter)
        r.write(0xd2e270, '<Q', managers)
        r.write(managers, '<Q', manager)
        profile = TrackerHistoryProfile((100., 200.), (2., 4., 8.), 0.25, (0.5, 2.), (0.125, 0.125))
        r.write(bounds+0x18, '<2f', *profile.bounds)
        r.write(jitter+0x1c, '<2f', *profile.line_thresholds)
        r.write(cfg+4, '<3f', *profile.border_bases)
        r.write(cfg+0x14, '<2f', *profile.direction_limits)
        r.write(cfg+0x20, '<f', profile.border_step)
        base_heap = r.heap
        rng = random.Random(20261108148)
        routes = set()
        for case in range(4000):
            r.heap = base_heap
            store = TrackerStore()
            record = bytearray(rng.randbytes(0x1f0))
            record[0x110:0x140] = bytes(48)
            struct.pack_into('<Q', record, 0x1a0, bounds)
            struct.pack_into('<I', record, 0x198, 0)
            record[0x10d] = rng.choice((0, 0, 1, 2, 3, 255))
            record[0x10e] = rng.randrange(16)
            for offset in (0x141, 0x142, 0x157, 0x1c1):
                record[offset] = rng.randrange(3)
            previous = (rng.choice((0., 1., 5., 50., 99., 100.)), rng.choice((0., 1., 5., 100., 199., 200.)))
            older = previous if case % 10 == 0 else (rng.uniform(0, 100), rng.uniform(0, 200))
            current = (rng.choice((0., 1., 100., rng.uniform(0, 100))), rng.choice((0., 1., 200., rng.uniform(0, 200))))
            for offset, point in ((0x28, previous), (0x30, older), (0x38, current)):
                struct.pack_into('<2f', record, offset, *point)
            store.records[0] = bytes(record)
            store.histories[0] = [rng.randbytes(8) for _ in range(rng.choice((0, 1, 509, 510, 511)))]
            r.uc.mem_write(obj, bytes(record))
            r.write(mapping, '<2Q', block, 0)
            r.uc.mem_write(block, b''.join(store.histories[0]) or bytes(8))
            r.write(obj+0x110, '<6Q', mapping, mapping, mapping+8, mapping+16, 0, len(store.histories[0]))
            source, frame_flag, irregular = rng.randrange(3), rng.randrange(3), rng.choice((0, 1, 2, 255))
            r.write(frame, '<4B', source, 0, 0, frame_flag)
            r.write(manager+0x488+0x2eaf, '<B', irregular)
            routes.add(prepare_history(store, 0, profile=profile, source=source, frame_flag=frame_flag, irregular=irregular))
            r.call(0x5c89dc, obj, frame)
            actual = bytearray(r.uc.mem_read(obj, 0x1f0))
            actual[0x110:0x140] = bytes(48)
            self.assertEqual(bytes(actual), store.records[0], case)
            start, count = r.read(obj+0x130, '<2Q')
            native_mapping = r.read(obj+0x118, '<Q')[0]
            self.assertEqual(count, len(store.histories[0]), case)
            history = [bytes(r.uc.mem_read(r.read(native_mapping+(i//512)*8, '<Q')[0]+(i % 512)*8, 8))
                       for i in range(start, start+count)]
            self.assertEqual(history, store.histories[0], case)
        self.assertEqual(routes, {'finished', 'threshold', 'seed', 'direction'})

import os
import random
import struct
import unittest
from touch_tracker_store import TrackerStore
from touch_tracker_position import fix_position


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
class TrackerPositionOracleTests(unittest.TestCase):
    def test_complete_forward_backward_application(self):
        from stock_runtime import StockRuntime
        r = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        obj, flag, bounds, cfg, region, mapping, block = [r.alloc(n) for n in (0x1f0, 16, 64, 64, 16, 16, 4096)]
        r.write(0xd2e3f0, '<Q', cfg)
        r.write(r.symbol('_ZGVZN25TouchProcessingSharedData8InstanceEvE8instance'), '<B', 1)
        shared = r.symbol('_ZZN25TouchProcessingSharedData8InstanceEvE8instance')
        rng = random.Random(20261108144)
        routes = set()
        accepted = 0
        for case in range(5000):
            store = TrackerStore()
            record = bytearray(rng.randbytes(0x1f0))
            status = rng.randrange(7)
            struct.pack_into('<I', record, 0xd4, status)
            struct.pack_into('<2f', record, 0, rng.uniform(0, 100), rng.uniform(0, 120))
            for offset in (0x20, 0x28, 0x38):
                struct.pack_into('<2f', record, offset, rng.uniform(-10, 110), rng.uniform(-10, 130))
            struct.pack_into('<2f', record, 0x40, rng.choice((0., 15., 30.)), rng.choice((0., 15., 30.)))
            struct.pack_into('<4f', record, 0x1d8, 5., 5., 50., 70.)
            record[0x10d] = rng.randrange(4)
            record[0x10f] = rng.randrange(3)
            record[0x154] = rng.randrange(2)
            record[0x148] = rng.randrange(3)
            record[0xd8] = rng.randrange(3)
            struct.pack_into('<I', record, 0x14c, rng.randrange(4))
            record[0x110:0x140] = bytes(48)
            struct.pack_into('<Q', record, 0x1a0, bounds)
            struct.pack_into('<Q', record, 0x1b8, region)
            store.records[0] = bytes(record)
            store.histories[0] = [rng.randbytes(8) for _ in range(case % 11)]
            r.uc.mem_write(obj, bytes(record))
            r.uc.mem_write(block, b''.join(store.histories[0]) or bytes(8))
            r.write(mapping, '<2Q', block, 0)
            r.write(obj+0x110, '<6Q', mapping, mapping, mapping+8, mapping+16, 0, len(store.histories[0]))
            r.write(bounds+0x18, '<2f', 100., 120.)
            margin, threshold = rng.choice((0., 1., 5.)), rng.choice((0., 1., 5.))
            r.write(cfg+0x24, '<2f', margin, threshold)
            virtual = (case % 3, 10, 20, 10, 20)
            r.write(region, '<5B', *virtual)
            previous, source = rng.randrange(3), rng.randrange(3)
            r.write(shared+0x20, '<I', previous)
            closed, route = fix_position(store, 0, bounds=(100., 120.), margin=margin,
                movement_threshold=threshold, source=source, previous_source=previous,
                virtual_region=virtual)
            r.call(0x5caa9c, obj, flag, source)
            actual = bytearray(r.uc.mem_read(obj, 0x1f0))
            actual[0x110:0x140] = bytes(48)
            self.assertEqual(bytes(actual), store.records[0], (case, route))
            self.assertEqual(r.read(flag, '<B')[0], closed, case)
            start, count = r.read(obj+0x130, '<2Q')
            self.assertEqual(count, len(store.histories[0]), case)
            self.assertEqual(bytes(r.uc.mem_read(block+start*8, count*8)), b''.join(store.histories[0]), case)
            routes.add(route)
            accepted += closed
        self.assertEqual(routes, {'backward', 'idle', 'virtual', 'forward'})
        self.assertGreater(accepted, 0)

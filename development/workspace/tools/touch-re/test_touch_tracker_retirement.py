import os
import random
import struct
import unittest
from touch_tracker_store import TrackerStore
from touch_tracker_retirement import clean_tracks, retire_old_tracks, force_close_tracks


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
class TrackerRetirementOracleTests(unittest.TestCase):
    def test_complete_clean_retire_and_force_close(self):
        from stock_runtime import StockRuntime
        r = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        obj = r.alloc(0x2740)
        r.write(r.symbol('_ZGVZN25TouchProcessingSharedData8InstanceEvE8instance'), '<B', 1)
        shared = r.symbol('_ZZN25TouchProcessingSharedData8InstanceEvE8instance')
        rng = random.Random(20261108151)
        for case in range(2000):
            records = []
            order = rng.sample(range(20), case % 21)
            active, previous_source = rng.randrange(256), rng.randrange(3)
            for i in range(20):
                record = bytearray(rng.randbytes(0x1f0))
                struct.pack_into('<I', record, 0xd4, rng.randrange(7))
                struct.pack_into('<I', record, 0x14c, rng.randrange(3))
                record[0x148] = rng.randrange(3)
                record[0x10d] = rng.randrange(3)
                record[0x190:0x198] = bytes(8)
                records.append(bytes(record))
            r.write(shared+0x20, '<I', previous_source)
            for function, native in ((clean_tracks, 0x5c704c), (retire_old_tracks, 0x5c708c), (force_close_tracks, 0x5c7130)):
                store = TrackerStore()
                store.records = list(records)
                store.order = list(order)
                store.active = active
                r.uc.mem_write(obj+0x20, b''.join(records))
                address = lambda i: obj+0x20+i*0x1f0
                r.write(obj, '<Q', address(order[0]) if order else 0)
                for a, b in zip(order, order[1:]):
                    r.write(address(a)+0x190, '<Q', address(b))
                r.write(obj+0x10, '<B', active)
                function(store, previous_source=previous_source)
                r.call(native, obj)
                self.assertEqual(r.read(obj+0x10, '<B')[0], store.active, (case, function.__name__))
                node = r.read(obj, '<Q')[0]
                for i in store.order:
                    self.assertEqual(node, address(i), (case, function.__name__))
                    node = r.read(node+0x190, '<Q')[0]
                self.assertEqual(node, 0, (case, function.__name__))
                for i in range(20):
                    actual = bytearray(r.uc.mem_read(address(i), 0x1f0))
                    actual[0x190:0x198] = bytes(8)
                    self.assertEqual(bytes(actual), store.records[i], (case, function.__name__, i))

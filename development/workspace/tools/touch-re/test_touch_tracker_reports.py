import os
import random
import struct
import unittest
from touch_tracker_store import TrackerStore
from touch_tracker_reports import TrackerReportProfile, TrackerReports, assemble_tracker_reports


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
class TrackerReportsOracleTests(unittest.TestCase):
    def test_complete_report_with_native_split_and_gap(self):
        from stock_runtime import StockRuntime
        r = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        obj, frame, output, buffer, counters, cfg, track_configs = [r.alloc(n) for n in
            (0x2740, 64, 16, 4+20*24, 20, 128, 20*128)]
        r.write(obj+0x26e8, '<Q', cfg)
        r.write(frame+8, '<Q', output)
        r.write(output, '<2Q', buffer, counters)
        r.write(r.symbol('_ZGVZN25TouchProcessingSharedData8InstanceEvE8instance'), '<B', 1)
        shared = r.symbol('_ZZN25TouchProcessingSharedData8InstanceEvE8instance')
        rng = random.Random(20261108145)
        for case in range(2000):
            profile = TrackerReportProfile(tuple(rng.choice((0.5, 1., 100.)) for _ in range(2)),
                tuple(rng.choice((0.5, 1., 2.)) for _ in range(2)), bool(case % 2),
                rng.choice((0, 1, 3, 10, 20, 255)), case % 7 == 0, 2 if case % 5 else 1,
                rng.randrange(2), (10000, 12000, 5000, 6000, 10000, 12000), 1000.)
            r.write(cfg, '<6I', *profile.geometry)
            r.write(cfg+0x38, '<4f', *profile.pitch, *profile.scale)
            r.write(cfg+0x74, '<B', profile.swapped)
            r.write(cfg+0x76, '<B', profile.split_disabled)
            r.write(obj+0x270c, '<2I', profile.topology, profile.axis)
            r.write(obj+0x2714, '<f', profile.gap)
            r.write(obj+0x271a, '<B', profile.maximum)
            sequence = rng.choice((0, 1, 5, 10, 50, 100, 65535))
            r.write(frame+0x2c, '<H', sequence)
            previous_source = rng.randrange(3)
            r.write(shared+0x20, '<I', previous_source)
            store = TrackerStore()
            store.order = rng.sample(range(20), case % 21)
            store.active = rng.randrange(21)
            geometries = []
            for i in range(20):
                record = bytearray(rng.randbytes(0x1f0))
                struct.pack_into('<I', record, 0xd4, rng.randrange(7))
                record[0x154:0x157] = bytes((rng.randrange(2), rng.randrange(3), rng.randrange(3)))
                record[0x148] = rng.randrange(3)
                record[0x10d] = rng.randrange(3)
                record[0x188] = rng.randrange(3)
                record[0x1c2:0x1c6] = bytes(rng.randrange(3) for _ in range(4))
                struct.pack_into('<4f', record, 8, *(rng.uniform(0, 120) for _ in range(4)))
                struct.pack_into('<2f', record, 0x38, rng.uniform(0, 100), rng.uniform(0, 120))
                struct.pack_into('<2f', record, 0x50, rng.uniform(0, 10), rng.uniform(0, 10))
                struct.pack_into('<2f', record, 0x58, rng.uniform(-20, 20), rng.uniform(-20, 20))
                struct.pack_into('<I', record, 0x14c, rng.randrange(3))
                struct.pack_into('<I', record, 0x1d0, rng.choice((0, 1, 5, 10, 50, 100, 65535, 0xffffffff)))
                struct.pack_into('<I', record, 0x198, rng.randrange(3))
                struct.pack_into('<I', record, 0x1c8, rng.randrange(2))
                struct.pack_into('<H', record, 0x1c6, rng.choice((0, 100, 1000)))
                struct.pack_into('<Q', record, 0x1a0, track_configs+i*128)
                geometry = (10000, 12000, rng.choice((4000, 5000)), rng.choice((5000, 6000)), 10000, 12000)
                geometries.append(geometry)
                r.write(track_configs+i*128, '<6I', *geometry)
                record[0x190:0x198] = bytes(8)
                store.records[i] = bytes(record)
            reports = TrackerReports()
            reports.data[:] = rng.randbytes(len(reports.data))
            reports.gaps = [rng.randrange(2**32) for _ in range(5)]
            r.uc.mem_write(buffer, bytes(reports.data))
            r.write(counters, '<5I', *reports.gaps)
            r.uc.mem_write(obj+0x20, b''.join(store.records))
            address = lambda i: obj+0x20+i*0x1f0
            r.write(obj, '<Q', address(store.order[0]) if store.order else 0)
            for a, b in zip(store.order, store.order[1:]):
                r.write(address(a)+0x190, '<Q', address(b))
            r.write(obj+0x10, '<B', store.active)
            assemble_tracker_reports(store, reports, profile=profile, track_geometries=geometries,
                                     sequence=sequence, previous_source=previous_source)
            r.call(0x5c5a0c, obj, frame)
            self.assertEqual(bytes(r.uc.mem_read(buffer, len(reports.data))), bytes(reports.data), case)
            self.assertEqual(r.read(counters, '<5I'), tuple(reports.gaps), case)
            self.assertEqual(r.read(obj+0x10, '<B')[0], store.active, case)
            for i in range(20):
                actual = bytearray(r.uc.mem_read(address(i), 0x1f0))
                actual[0x190:0x198] = bytes(8)
                self.assertEqual(bytes(actual), store.records[i], (case, i))

import os
import random
import struct
import unittest
from touch_tracker_store import TrackerStore
from touch_tracker_reports import TrackerReportProfile, TrackerReports
from touch_tracker_post import TrackerPostProfile, process_tracker_post


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
class TrackerPostOracleTests(unittest.TestCase):
    def test_complete_postprocessing(self):
        from stock_runtime import StockRuntime
        r = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        obj, frame, output, buffer, counters, cfg, track_configs = [r.alloc(n) for n in
            (0x2740, 64, 16, 4+20*24, 20, 128, 20*128)]
        r.write(obj+0x26e8, '<Q', cfg)
        r.write(frame+8, '<Q', output)
        r.write(output, '<2Q', buffer, counters)
        r.write(r.symbol('_ZGVZN25TouchProcessingSharedData8InstanceEvE8instance'), '<B', 1)
        shared = r.symbol('_ZZN25TouchProcessingSharedData8InstanceEvE8instance')
        prediction, region, mappings, blocks = [r.alloc(n) for n in (64, 16, 20*16, 20*4096)]
        r.write(0xd2e3f0, '<Q', prediction)
        r.write(prediction+0x24, '<2f', 5., 1.)
        r.write(region, '<5B', 1, 10, 20, 10, 20)
        rng = random.Random(20261108146)
        for case in range(1500):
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
            current_source, forward_source = rng.randrange(3), rng.randrange(3)
            r.write(shared+0x24, '<I', current_source)
            r.write(shared+0x1c, '<2B', 0, 1)
            r.write(obj+0x2718, '<B', forward_source)
            store = TrackerStore()
            store.order = rng.sample(range(20), case % 21)
            store.active = rng.randrange(21)
            geometries = []
            for i in range(20):
                record = bytearray(rng.randbytes(0x1f0))
                struct.pack_into('<I', record, 0xd4, rng.randrange(7))
                record[0x154:0x157] = bytes((rng.randrange(2), rng.randrange(3), rng.randrange(3)))
                record[0x148] = rng.randrange(3)
                record[0x10d] = rng.randrange(4)
                record[0x10f] = rng.randrange(3)
                record[0xd8] = rng.randrange(3)
                struct.pack_into('<2f', record, 0, rng.uniform(0, 100), rng.uniform(0, 120))
                struct.pack_into('<2f', record, 0x20, rng.uniform(-10, 110), rng.uniform(-10, 130))
                struct.pack_into('<2f', record, 0x28, rng.uniform(0, 100), rng.uniform(0, 120))
                struct.pack_into('<2f', record, 0x40, 15., 15.)
                struct.pack_into('<4f', record, 0x1d8, 5., 5., 50., 70.)
                struct.pack_into('<Q', record, 0x1b8, region)
                record[0x110:0x140] = bytes(48)
                store.histories[i] = [rng.randbytes(8) for _ in range(case % 5)]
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
                r.write(track_configs+i*128+0x18, '<2f', 100., 120.)
                record[0x190:0x198] = bytes(8)
                store.records[i] = bytes(record)
            reports = TrackerReports()
            reports.data[:] = rng.randbytes(len(reports.data))
            reports.gaps = [rng.randrange(2**32) for _ in range(5)]
            r.uc.mem_write(buffer, bytes(reports.data))
            r.write(counters, '<5I', *reports.gaps)
            r.uc.mem_write(obj+0x20, b''.join(store.records))
            address = lambda i: obj+0x20+i*0x1f0
            for i in range(20):
                r.write(mappings+i*16, '<2Q', blocks+i*4096, 0)
                r.uc.mem_write(blocks+i*4096, b''.join(store.histories[i]) or bytes(8))
                r.write(address(i)+0x110, '<6Q', mappings+i*16, mappings+i*16, mappings+i*16+8, mappings+i*16+16, 0, len(store.histories[i]))
            r.write(obj, '<Q', address(store.order[0]) if store.order else 0)
            for a, b in zip(store.order, store.order[1:]):
                r.write(address(a)+0x190, '<Q', address(b))
            r.write(obj+0x10, '<B', store.active)
            post_profile = TrackerPostProfile(profile, 5., 1., ((100., 120.),)*20, ((1, 10, 20, 10, 20),)*20, tuple(geometries))
            flag = process_tracker_post(store, reports, profile=post_profile, sequence=sequence,
                previous_source=previous_source, current_source=current_source, forward_source=forward_source)
            r.call(0x5c6764, obj, frame)
            self.assertEqual(r.read(shared+0x1c, '<2B'), (0, 1) if flag is None else (1, flag), case)
            self.assertEqual(bytes(r.uc.mem_read(buffer, len(reports.data))), bytes(reports.data), case)
            self.assertEqual(r.read(counters, '<5I'), tuple(reports.gaps), case)
            self.assertEqual(r.read(obj+0x10, '<B')[0], store.active, case)
            for i in range(20):
                actual = bytearray(r.uc.mem_read(address(i), 0x1f0))
                start, count = r.read(address(i)+0x130, '<2Q')
                self.assertEqual(count, len(store.histories[i]), (case, i))
                self.assertEqual(bytes(r.uc.mem_read(blocks+i*4096+start*8, count*8)), b''.join(store.histories[i]), (case, i))
                actual[0x110:0x140] = bytes(48)
                actual[0x190:0x198] = bytes(8)
                self.assertEqual(bytes(actual), store.records[i], (case, i))

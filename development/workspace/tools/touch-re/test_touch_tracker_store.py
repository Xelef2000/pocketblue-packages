import os
import random
import struct
import unittest
from touch_tracker_store import TrackerStore, TrackerInitializationProfile


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
class TrackerStoreOracleTests(unittest.TestCase):
    def test_complete_initialization(self):
        from stock_runtime import StockRuntime
        r = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        track, report, matching, small, managers, manager = [r.alloc(n) for n in
            (0x1f0, 64, 128, 16, 24, 0x3400)]
        r.write(0xd2e3d0, '<Q', matching)
        r.write(0xd2e3c8, '<Q', small)
        r.write(r.symbol('_ZN17ProjectTuningMngr25mppProjectTuningMngrArrayE'), '<Q', managers)
        r.write(managers, '<3Q', manager, manager, manager)
        mapping, block = r.alloc(16), r.alloc(4096)
        rng = random.Random(20261108140)
        for case in range(3000):
            store = TrackerStore()
            previous = bytearray(rng.randbytes(0x1f0))
            previous[0x110:0x140] = bytes(48)
            struct.pack_into('<I', previous, 0x198, case % 3)
            store.records[0] = bytes(previous)
            incoming = rng.randbytes(52)
            profile = TrackerInitializationProfile(rng.randrange(256), (rng.randrange(256), rng.randrange(256)))
            source, kind, mode, identifier, config, irregular = (rng.randrange(256) for _ in range(6))
            r.write(matching+0x56, '<B', profile.radius)
            r.write(small+4, '<B', profile.small_limits[0])
            r.write(small+7, '<B', profile.small_limits[1])
            r.write(manager+0x488+0x2eaf, '<B', irregular)
            r.uc.mem_write(track, bytes(previous))
            length = rng.choice((0, 1, 20, 511))
            store.histories[0] = [(1., 2.)]*length
            r.write(mapping, '<2Q', block, 0)
            r.write(track+0x110, '<6Q', mapping, mapping, mapping+8, mapping+16, 0, length)
            r.uc.mem_write(report, incoming)
            store.initialize(0, incoming, profile=profile, source=source, kind=kind,
                             mode=mode, identifier=identifier, config_byte=config, irregular=irregular)
            r.call(0x5ca55c, track, report, source, kind, mode, identifier, config)
            actual = bytes(r.uc.mem_read(track, 0x1f0))
            self.assertEqual(actual, store.records[0], case)
            self.assertEqual(store.histories[0], [])

    def test_complete_admission_and_list_append(self):
        from stock_runtime import StockRuntime
        r = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        obj, report, matching, small, managers, manager, cfg = [r.alloc(n) for n in
            (0x2740, 64, 128, 16, 24, 0x3400, 128)]
        r.write(0xd2e3d0, '<Q', matching)
        r.write(0xd2e3c8, '<Q', small)
        r.write(r.symbol('_ZN17ProjectTuningMngr25mppProjectTuningMngrArrayE'), '<Q', managers)
        r.write(managers, '<3Q', manager, manager, manager)
        r.write(obj+0x26e8, '<Q', cfg)
        rng = random.Random(20261108141)
        reasons = set()
        for case in range(1500):
            store = TrackerStore()
            for i in range(20):
                record = bytearray(rng.randbytes(0x1f0))
                status = 0 if case % 3 == 0 else rng.randrange(6)
                struct.pack_into('<I', record, 0xd4, status)
                struct.pack_into('<I', record, 0x198, case % 3)
                record[0x110:0x140] = bytes(48)
                record[0x190:0x198] = bytes(8)
                store.records[i] = bytes(record)
                if status:
                    store.order.append(i)
            rng.shuffle(store.order)
            original_order = list(store.order)
            store.active = rng.choice((len(store.order), 0, 20))
            store.opened = rng.randrange(256)
            store.identifier = rng.choice((0, 65532, 65533, 65534, 65535))
            r.uc.mem_write(obj+0x20, b''.join(store.records))
            address = lambda i: obj+0x20+i*0x1f0
            r.write(obj, '<Q', address(store.order[0]) if store.order else 0)
            for a, b in zip(store.order, store.order[1:]):
                r.write(address(a)+0x190, '<Q', address(b))
            r.write(obj+0x10, '<2B', store.active, store.opened)
            r.write(obj+0x1a, '<H', store.identifier)
            profile = TrackerInitializationProfile(rng.randrange(256), (rng.randrange(256), rng.randrange(256)))
            r.write(matching+0x56, '<B', profile.radius)
            r.write(small+4, '<B', profile.small_limits[0])
            r.write(small+7, '<B', profile.small_limits[1])
            source, kind, config, irregular = (rng.randrange(3) for _ in range(4))
            r.write(manager+0x488+0x2eaf, '<B', irregular)
            r.write(obj+0x2719, '<B', config)
            incoming = bytearray(rng.randbytes(52))
            struct.pack_into('<2f', incoming, 0, rng.choice((0., 5., 50., 99.)), rng.choice((0., 5., 60., 119.)))
            incoming[0x29] = rng.randrange(2)
            margin = rng.choice((0., 1., 10.))
            blocked = (rng.randrange(2), rng.randrange(2))
            r.write(obj+0x26f0, '<f', margin)
            r.write(cfg+0x18, '<2f', 100., 120.)
            r.write(obj+0x2708, '<2B', *blocked)
            r.uc.mem_write(report, bytes(incoming))
            updated, slot, reason = store.open(incoming, profile=profile, source=source,
                kind=kind, config_byte=config, irregular=irregular,
                margin=margin, bounds=(100., 120.), blocked=blocked)
            reasons.add(reason)
            r.call(0x5c5ed0, obj, report, source, kind)
            self.assertEqual(bytes(r.uc.mem_read(report, 52)), updated, case)
            self.assertEqual(r.read(obj+0x10, '<2B'), (store.active, store.opened), case)
            self.assertEqual(r.read(obj+0x1a, '<H')[0], store.identifier, case)
            for i in range(20):
                actual = bytearray(r.uc.mem_read(address(i), 0x1f0))
                actual[0x190:0x198] = bytes(8)
                self.assertEqual(bytes(actual), store.records[i], (case, i))
            links = []
            node = r.read(obj, '<Q')[0]
            while node:
                self.assertLess(len(links), 20)
                links.append((node-obj-0x20)//0x1f0)
                node = r.read(node+0x190, '<Q')[0]
            self.assertEqual(links, original_order+([] if slot is None else [slot]), case)
            self.assertEqual(links, store.order, case)
        self.assertTrue({'capacity', 'enabled', 'disabled', 'interior', 'left', 'right', 'top', 'bottom', 'no-slot'} <= reasons)

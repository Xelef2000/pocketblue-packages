import os
import random
import struct
import unittest
from touch_tracker_store import TrackerStore
from touch_tracker_jitter import TrackerJitterProfile, restrict_jitter


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
class TrackerJitterOracleTests(unittest.TestCase):
    def test_complete_region_and_jitter_update(self):
        from stock_runtime import StockRuntime
        r = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        obj, cfg, flags, managers, manager = [r.alloc(n) for n in (0x1f0, 192, 16, 24, 256)]
        r.write(0xd2e3d8, '<Q', cfg)
        r.write(r.symbol('_ZN17ProjectTuningMngr25mppProjectTuningMngrArrayE'), '<Q', managers)
        r.write(managers, '<3Q', manager, manager, manager)
        rng = random.Random(20261108150)
        seen = set()
        for case in range(4000):
            tables = tuple(tuple(tuple(rng.choice((0.125, 0.5, 1., 2., 5.)) for _ in range(6))
                                 for _ in range(2)) for _ in range(2))
            profile = TrackerJitterProfile(tables, (rng.randrange(3), rng.randrange(3)),
                rng.randrange(2), 100., rng.choice((0.125, 0.5, 1.)), rng.randrange(10), 1)
            for alternate, offset in enumerate((0xc, 0x58)):
                for source in range(2):
                    r.write(cfg+offset+source*0x20, '<6f', *tables[alternate][source])
            r.write(cfg+0x98, '<fB', profile.minimum, profile.settling_limit)
            r.write(flags, '<2B', *profile.region_flags)
            r.write(manager+0x75, '<B', profile.axis)
            r.write(manager+0x18, '<2f', profile.length, profile.length)
            record = bytearray(rng.randbytes(0x1f0))
            for offset in (0, 0xdc, 0x160, 0x38):
                struct.pack_into('<2f', record, offset, rng.uniform(0, 100), rng.uniform(0, 100))
            struct.pack_into('<I', record, 0xe4, rng.randrange(5))
            struct.pack_into('<I', record, 0xe8, rng.randrange(20))
            record[0xec:0xf1] = bytes(rng.randrange(3) for _ in range(5))
            struct.pack_into('<I', record, 0x198, case % 3)
            struct.pack_into('<Q', record, 0x1b0, flags)
            store = TrackerStore()
            store.records[0] = bytes(record)
            r.uc.mem_write(obj, bytes(record))
            source = rng.randrange(3)
            seen.add(restrict_jitter(store, 0, profile=profile, source=source))
            r.call(0x5c90c0, obj, source)
            self.assertEqual(bytes(r.uc.mem_read(obj, 0x1f0)), store.records[0], case)
        self.assertEqual(seen, {(0, 0), (0, 1), (1, 0), (1, 1)})

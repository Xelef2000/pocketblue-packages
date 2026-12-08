import os
import random
import struct
import unittest
from touch_tracker_store import TrackerStore
from touch_tracker_matching import nearest_track


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
class TrackerSelectionOracleTests(unittest.TestCase):
    def test_native_nearest_selection_with_ties_and_ineligible_tracks(self):
        from stock_runtime import StockRuntime
        from unicorn import UC_HOOK_CODE, arm64_const as arm
        from reference_touch_velocity_hook import get_float
        r = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        obj, report, frame = r.alloc(0x2740), r.alloc(52), r.alloc(64)
        selected = []
        def capture(uc, address, size, unused):
            if address == 0x5c62cc:
                track = uc.reg_read(arm.UC_ARM64_REG_X1)
                selected.append(((track-obj-0x20)//0x1f0, get_float(uc, arm.UC_ARM64_REG_S0)))
            else:
                selected.append((None, float.fromhex('0x1.fffffep+127')))
            uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))
        for address in (0x5c62cc, 0x5c5ed0):
            r.uc.hook_add(UC_HOOK_CODE, capture, begin=address, end=address)
        rng = random.Random(20261108161)
        for case in range(3000):
            store = TrackerStore()
            store.order = rng.sample(range(20), case % 21)
            incoming = bytearray(52)
            struct.pack_into('<2f', incoming, 0, rng.uniform(-300, 300), rng.uniform(-300, 300))
            for i in range(20):
                record = bytearray(0x1f0)
                struct.pack_into('<I', record, 0xd4, rng.randrange(8))
                record[0x108] = rng.choice((0, 0, 0, 1, 2))
                # Equal distances must preserve linked order, not slot order.
                position = (10., 20.) if case % 3 == 0 else (rng.uniform(-300, 300), rng.uniform(-300, 300))
                struct.pack_into('<2f', record, 0x20, *position)
                store.records[i] = bytes(record)
                r.uc.mem_write(obj+0x20+i*0x1f0, bytes(record))
            address = lambda i: obj+0x20+i*0x1f0
            r.write(obj, '<Q', address(store.order[0]) if store.order else 0)
            for a, b in zip(store.order, store.order[1:]):
                r.write(address(a)+0x190, '<Q', address(b))
            r.uc.mem_write(report, bytes(incoming))
            selected.clear()
            r.call(0x5c6eb0, obj, report, frame)
            self.assertEqual(selected, [nearest_track(store, incoming)], case)

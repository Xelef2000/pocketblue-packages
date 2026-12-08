import os
import random
import struct
import unittest
from touch_tracker_store import TrackerStore
from touch_tracker_prepare import TrackerFrameState, TrackerPreparation, tracker_handoff


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
class TrackerPreparationOracleTests(unittest.TestCase):
    def test_frame_prediction_and_linked_head_feedback(self):
        from stock_runtime import StockRuntime
        from unicorn import UC_HOOK_CODE, arm64_const as arm
        r = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        obj, frame, cfg = r.alloc(0x2740), r.alloc(32), r.alloc(16)
        r.write(obj+0x2700, '<Q', cfg)
        r.write(r.symbol('_ZGVZN25TouchProcessingSharedData8InstanceEvE8instance'), '<B', 1)
        shared = r.symbol('_ZZN25TouchProcessingSharedData8InstanceEvE8instance')
        setter = r.symbol('_ZN25TouchProcessingSharedData21SetCurrentTouchSourceE14eREPORT_SOURCE')
        noises = []
        def callback(uc, address, size, unused):
            noises.append(uc.reg_read(arm.UC_ARM64_REG_X0))
            uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))
        r.uc.hook_add(UC_HOOK_CODE, callback, begin=0xc2a090, end=0xc2a090)
        rng = random.Random(20261108142)
        for case in range(2000):
            store = TrackerStore()
            store.order = rng.sample(range(20), case % 21)
            store.active = rng.randrange(3)
            store.opened = rng.randrange(256)
            for i in range(20):
                record = bytearray(rng.randbytes(0x1f0))
                struct.pack_into('<I', record, 0xd4, rng.randrange(6))
                struct.pack_into('<4f', record, 0x18, *(rng.uniform(-100, 100) for _ in range(4)))
                struct.pack_into('<2f', record, 0x58, rng.uniform(-10, 10), rng.uniform(-10, 10))
                struct.pack_into('<f', record, 0x70, rng.choice((0., 1., 10., float('nan'))))
                record[0x190:0x198] = bytes(8)
                record[0x154:0x156] = bytes((rng.randrange(3), rng.randrange(3)))
                record[0x10d] = rng.randrange(3)
                record[0x1d4] = rng.randrange(3)
                store.records[i] = bytes(record)
            address = lambda i: obj+0x20+i*0x1f0
            r.uc.mem_write(obj+0x20, b''.join(store.records))
            r.write(obj, '<Q', address(store.order[0]) if store.order else 0)
            for a, b in zip(store.order, store.order[1:]):
                r.write(address(a)+0x190, '<Q', address(b))
            r.write(obj+0x10, '<2B', store.active, store.opened)
            state = TrackerFrameState(rng.randrange(3), rng.randrange(3))
            r.write(obj+0x2718, '<2B', state.previous_flag, state.current_flag)
            threshold = rng.choice((0., 1., 10.))
            r.write(cfg+4, '<f', threshold)
            incoming = TrackerPreparation(rng.choice((0., 0.5, 1., 10.)),
                rng.randrange(3), (rng.randrange(3), rng.randrange(3)),
                rng.randrange(3), rng.randrange(3), rng.randrange(3))
            r.write(frame+0x14, '<f', incoming.delta)
            r.write(frame+0x10, '<B', incoming.carried)
            r.write(frame+0x1a, '<5B', incoming.noise, incoming.blocked[1],
                    incoming.blocked[0], incoming.irregular, incoming.flag)
            expected_noise = state.prepare(store, incoming, velocity_threshold=threshold)
            noises.clear()
            r.call(0x5c5714, obj, frame)
            self.assertEqual(noises, [expected_noise], case)
            self.assertEqual(r.read(obj+0x2718, '<2B'), (state.previous_flag, state.current_flag), case)
            self.assertEqual(r.read(obj+0x2708, '<2B'), state.blocked, case)
            self.assertEqual(r.read(obj+0x18, '<2B'), (state.high_noise, state.enough_velocity), case)
            self.assertEqual(r.read(obj+0x14, '<f')[0], state.delta, case)
            self.assertEqual(r.read(obj+0x11, '<B')[0], store.opened, case)
            for i in range(20):
                actual = bytearray(r.uc.mem_read(address(i), 0x1f0))
                actual[0x190:0x198] = bytes(8)
                self.assertEqual(bytes(actual), store.records[i], (case, i))
            source = rng.randrange(3)
            r.call(setter, shared, source)
            r.write(shared+0x1c, '<2B', 0, 1)
            flag = tracker_handoff(store, source=source)
            r.call(0x5c681c, obj)
            self.assertEqual(r.read(shared+0x1c, '<2B'), (0, 1) if flag is None else (1, flag), case)

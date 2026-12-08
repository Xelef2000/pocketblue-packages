import os
import random
import struct
import unittest
from touch_tracker_store import TrackerStore
from touch_tracker_close import close_tracks


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
class TrackerCloseOracleTests(unittest.TestCase):
    def test_complete_array_closure(self):
        from stock_runtime import StockRuntime
        r = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        obj, frame, inputs, bounds, small, matching, prediction, fast, managers, manager = [r.alloc(n)
            for n in (0x2740, 64, 32, 128, 16, 128, 32, 32, 24, 0x3400)]
        for pointer, value in ((0xd2e3c8, small), (0xd2e3d0, matching),
                              (0xd2e3f8, prediction), (0xd2e418, fast)):
            r.write(pointer, '<Q', value)
        r.write(obj+0x26f8, '<Q', matching)
        r.write(r.symbol('_ZN17ProjectTuningMngr25mppProjectTuningMngrArrayE'), '<Q', managers)
        r.write(managers, '<3Q', manager, manager, manager)
        r.write(obj+0x270c, '<I', 0)
        r.write(r.symbol('_ZGVZN25TouchProcessingSharedData8InstanceEvE8instance'), '<B', 1)
        shared = r.symbol('_ZZN25TouchProcessingSharedData8InstanceEvE8instance')
        rng = random.Random(20261108143)
        reasons = set()
        for case in range(2000):
            store = TrackerStore()
            store.order = rng.sample(range(20), case % 21)
            store.active = rng.randrange(21)
            config = dict(width=100., height=120., high_noise=rng.randrange(3),
                small_limit=rng.randrange(8), noise_limit=rng.randrange(8),
                fast_threshold=5., fast_limit=rng.randrange(8), radius_step=0.5)
            context = dict(source=rng.randrange(3), noise=rng.randrange(3), delta=0.25)
            if case % 50 == 1:
                store.active = 1
                config.update(high_noise=0, fast_limit=5)
                context.update(source=0, noise=1)
            previous_source = rng.randrange(3)
            carried, irregular = rng.randrange(3), rng.choice((0, 1, 9, 10, 255))
            if case % 50 == 1:
                carried = 0
            r.write(shared+0x20, '<I', previous_source)
            r.write(manager+0x488+0x2eaf, '<B', irregular)
            r.write(inputs+0x10, '<B', carried)
            r.write(obj+0x14, '<f', 0.125)
            r.write(bounds+0x18, '<2f', config['width'], config['height'])
            r.write(0xd2e3c0, '<B', config['high_noise'])
            r.write(small+(5 if context['source'] == 0 else 8), '<B', config['small_limit'])
            r.write(prediction+12, '<B', config['noise_limit'])
            r.write(fast+4, '<f', config['fast_threshold'])
            r.write(fast+8, '<B', config['fast_limit'])
            r.write(matching+0x48, '<f', config['radius_step'])
            r.write(frame, '<B', context['source'])
            r.write(frame+0x28, '<B', context['noise'])
            r.write(frame+0x24, '<f', context['delta'])
            for i in range(20):
                record = bytearray(rng.randbytes(0x1f0))
                struct.pack_into('<I', record, 0xd4, rng.randrange(7))
                struct.pack_into('<2f', record, 0x20, rng.choice((0., 20., 100.)), rng.choice((0., 20., 120.)))
                struct.pack_into('<f', record, 0x70, rng.choice((0., 5., 10.)))
                struct.pack_into('<f', record, 0xf8, 1.)
                struct.pack_into('<f', record, 0x144, 0.5)
                struct.pack_into('<H', record, 0xf2, rng.randrange(10))
                record[0x104] = rng.randrange(12)
                record[0x106] = rng.choice((0, 1, 255))
                record[0x109] = rng.randrange(2)
                record[0x10d] = rng.randrange(3)
                record[0x188] = rng.randrange(2)
                struct.pack_into('<I', record, 0x14c, rng.randrange(2))
                struct.pack_into('<Q', record, 0x1a0, bounds)
                record[0x110:0x140] = bytes(48)
                store.histories[i] = [None]*rng.randrange(3)
                struct.pack_into('<Q', record, 0x138, len(store.histories[i]))
                if case % 50 == 1:
                    struct.pack_into('<I', record, 0xd4, 2)
                    struct.pack_into('<2f', record, 0x20, 20., 20.)
                    struct.pack_into('<f', record, 0x70, 10.)
                    record[0x188] = record[0x109] = 0
                    record[0x104] = 1
                record[0x190:0x198] = bytes(8)
                store.records[i] = bytes(record)
            address = lambda i: obj+0x20+i*0x1f0
            r.uc.mem_write(obj+0x20, b''.join(store.records))
            r.write(obj, '<Q', address(store.order[0]) if store.order else 0)
            for a, b in zip(store.order, store.order[1:]):
                r.write(address(a)+0x190, '<Q', address(b))
            r.write(obj+0x10, '<B', store.active)
            reasons.update(close_tracks(store, config=config, frame=context, carried=carried,
                irregular_count=irregular, previous_source=previous_source,
                array_delta=0.125, array_radius_step=config['radius_step']))
            r.call(0x5c585c, obj, frame, inputs)
            self.assertEqual(r.read(obj+0x10, '<B')[0], store.active, case)
            for i in range(20):
                actual = bytearray(r.uc.mem_read(address(i), 0x1f0))
                actual[0x190:0x198] = bytes(8)
                self.assertEqual(bytes(actual), store.records[i], (case, i))
        self.assertEqual(reasons, {'irregular', 'state-one', 'special', 'source-grace',
            'small', 'noise', 'fast', 'matched', 'history', 'close'})

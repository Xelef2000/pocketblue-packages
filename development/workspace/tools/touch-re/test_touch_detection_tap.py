import os
import random
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
class DetectionTapTests(unittest.TestCase):
    def test_history_decision_and_callbacks(self):
        from stock_runtime import StockRuntime
        from reference_touch_detection_tap_hook import install_reference_touch_detection_tap
        from unicorn import UC_HOOK_CODE, arm64_const as arm
        runtimes = [StockRuntime(os.environ['DUO2_STOCK_LIBRARY']) for _ in range(2)]
        traces = [[], []]
        palm = [0]
        for r, trace in zip(runtimes, traces):
            obj, track, cfg, frame, region = [r.alloc(n) for n in (0x19650, 0x270, 0xe70, 16, 16)]
            r.write(r.symbol('_ZGVZN25TouchProcessingSharedData8InstanceEvE8instance'), '<B', 1)
            def callback(uc, address, size, unused, r=r, trace=trace):
                args = tuple(uc.reg_read(getattr(arm, 'UC_ARM64_REG_X'+str(i))) for i in range(2 if address == 0xc2a8b0 else 3))
                trace.append((address, args))
                if address == 0xc2a8b0:
                    uc.reg_write(arm.UC_ARM64_REG_X0, palm[0])
                else:
                    r.write(track+0x3c, '<I', args[2])
                    # Subsequent writes must re-read callback-mutated ring/config.
                    r.write(track+0x259, '<B', (r.read(track+0x259, '<B')[0]+1)%10)
                    r.write(cfg+0xe30+19, '<B', 2)
                    r.write(cfg+0xe44+19, '<B', 2)
                uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))
            for address in (0xc2a8b0, 0xc2a6f0):
                r.uc.hook_add(UC_HOOK_CODE, callback, begin=address, end=address)
        stats = install_reference_touch_detection_tap(runtimes[1])
        rng = random.Random(2026110844)
        a = runtimes[0]
        for case in range(12000):
            a.uc.mem_write(obj, rng.randbytes(a.heap-obj))
            a.write(obj+0x16608, '<Q', cfg)
            a.write(obj+0x16538, '<Q', frame)
            a.write(obj+0xc588, '<Q', region)
            a.write(region, '<5B', rng.choice([0, 1, 1, 2]), 0, 20, 0, 20)
            a.write(track, '<2f', rng.randrange(-1, 22), rng.randrange(-1, 22))
            a.write(obj+0x16520, '<B', rng.choice([0, 1, 1, 2]))
            a.write(obj+0xf3de, '<B', rng.choice([0, 0, 1]))
            a.write(obj+0x16580, '<B', rng.randrange(3))
            a.write(cfg+0x8d8, '<B', rng.choice([0, 1, 1, 2]))
            a.write(cfg+0xe60, '<B', rng.choice([5, 10, 15, 252, 255]))
            a.write(frame+8, '<B', rng.randrange(3))
            a.write(track+0x42, '<B', rng.choice([0, 1, 1, 2]))
            a.write(track+0x43, '<B', rng.randrange(3))
            a.write(track+0x44, '<B', rng.choice([0, 0, 1, 2]))
            age = rng.choice([1, 2, 3, 5, 9, 10, 11, 20, 255])
            a.write(track+0x2c, '<H', age)
            a.write(track+0x34, '<H', rng.choice([0, 0, 1, 2, 3]))
            a.write(track+0x254, '<H', rng.choice([1, 2, 3, 5, 10, 20]))
            a.write(track+0x54, '<f', rng.choice([0., 1., 4., 5.]))
            a.write(track+0x50, '<f', age*rng.choice([0., 1., 2.4, 3.]))
            index = rng.randrange(10)
            a.write(track+0x259, '<B', index)
            strength_index = rng.randrange(256)
            a.write(track+0x36, '<B', strength_index)
            a.write(obj+0xc590+strength_index*4, '<f', rng.choice([.09, .095, .1, .11, .15, .2, 1.]))
            for off in (0xe30, 0xe44):
                a.write(cfg+off, '<2h3H', rng.randrange(-2, 8), rng.randrange(-2, 8), 2, 3, rng.choice([5, 10, 20]))
                a.write(cfg+off+10, '<3B', rng.choice([1, 2, 3]), rng.choice([1, 2, 3]), rng.choice([5, 10, 20]))
                a.write(cfg+off+13, '<5b', *[rng.choice([-2, 0, 1, 3, 5, 10]) for _ in range(5)])
                a.write(cfg+off+18, '<2B', rng.choice([0, 2, 10, 20]), rng.choice([0, 1, 2, 10]))
            common = rng.randrange(10)
            for i in range(10):
                off = track+0x60+i*0x30
                a.write(off, '<5f', common+rng.choice([0, 0, 1, 4]), common+rng.choice([0, 0, 1, 4]),
                        rng.randrange(-2, 16), rng.randrange(-2, 10), rng.randrange(-2, 16))
                a.write(off+24, '<I', rng.choice([4, 4, 4, 4, 1, 0, 2]) if case%3 else 4)
            palm[0] = rng.choice([0, 0, 1, 2, 3])
            before = bytes(a.uc.mem_read(obj, a.heap-obj))
            for r, trace in zip(runtimes, traces):
                trace.clear()
                r.uc.mem_write(obj, before)
                r.call(0x5e5b84, obj, track)
            self.assertEqual(traces[0], traces[1], (case, stats))
            self.assertEqual(bytes(a.uc.mem_read(obj, a.heap-obj)),
                             bytes(runtimes[1].uc.mem_read(obj, a.heap-obj)), case)
        self.assertGreater(stats['applied'], 0)
        self.assertEqual(set(stats['modes']), {0, 1})
        self.assertEqual(set(stats['reasons']), {'accepted', 'age', 'streak', 'kind', 'large', 'virtual',
                                               'peak', 'strength', 'history-kind', 'motion', 'low-signal',
                                               'background', 'contrast'})

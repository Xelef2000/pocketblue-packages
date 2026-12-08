import os
import random
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
class DetectionCleanerTests(unittest.TestCase):
    def test_complete_decisions(self):
        from stock_runtime import StockRuntime
        from reference_touch_detection_cleaner_hook import install_reference_touch_detection_cleaner
        from unicorn import UC_HOOK_CODE, arm64_const as arm
        runtimes = [StockRuntime(os.environ['DUO2_STOCK_LIBRARY']) for _ in range(2)]
        traces = [[], []]
        palm, mutated_index = [0], [0]
        for r, trace in zip(runtimes, traces):
            obj, track, cfg, frame = [r.alloc(n) for n in (0x19650, 0x270, 0xe30, 16)]
            def callback(uc, address, size, unused, r=r, trace=trace):
                trace.append(tuple(uc.reg_read(reg) for reg in (arm.UC_ARM64_REG_X0, arm.UC_ARM64_REG_X1)))
                r.write(track+0x259, '<B', mutated_index[0])
                uc.reg_write(arm.UC_ARM64_REG_X0, palm[0])
                uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))
            r.uc.hook_add(UC_HOOK_CODE, callback, begin=0xc2a8b0, end=0xc2a8b0)
        stats = install_reference_touch_detection_cleaner(runtimes[1])
        rng = random.Random(2026110847)
        a = runtimes[0]
        for case in range(10000):
            a.uc.mem_write(obj, rng.randbytes(a.heap-obj))
            a.write(obj+0x16608, '<Q', cfg)
            a.write(obj+0x16538, '<Q', frame)
            a.write(obj+0x16580, '<B', rng.randrange(3))
            a.write(frame, '<2f', rng.randrange(20), rng.randrange(20))
            a.write(frame+8, '<B', rng.randrange(3))
            a.write(track, '<2f', rng.randrange(20), rng.randrange(20))
            index = rng.randrange(10)
            mutated_index[0] = rng.randrange(10)
            palm[0] = rng.randrange(4)
            a.write(track+0x259, '<B', index)
            a.write(track+0x2c, '<H', rng.choice([0, 1, 2, 3, 5, 10, 11, 254, 255]))
            a.write(track+0x250, '<H', rng.choice([0, 1, 2, 3, 10, 255]))
            a.write(track+0x30, '<H', rng.randrange(8))
            a.write(track+0x254, '<H', rng.randrange(10))
            a.write(track+0x36, '<B', rng.randrange(256))
            a.write(obj+0xc590+a.read(track+0x36, '<B')[0]*4, '<f', rng.choice([0., .11, .12, .15, 1.]))
            a.write(track+0x50, '<f', rng.choice([0., 1., 3., 10., 30., 1000.]))
            a.write(track+0x54, '<f', rng.choice([0., 1., 4., 5.]))
            for i in range(10):
                values = rng.choice([(-9999.,)*4, (-101.,)*4, (-100.,)*4,
                                     (0., 0., 10., 0.), (0., 0., 5., 5.),
                                     tuple(rng.uniform(-5, 20) for _ in range(4))])
                if case%5 == 0:
                    values = (0., 0., 10., 0.)
                if case%7 == 0:
                    values = (-9999.,)*4
                a.write(track+0x68+i*0x30, '<4f', *values)
                a.write(track+0x78+i*0x30, '<I', rng.choice([0, 1, 2, 3, 4, 4, 4, 5]))
            a.write(cfg+0xcb4, '<h', rng.choice([-10000, -101, -100, 0, 10]))
            a.write(cfg+0xe00, '<3f', rng.choice([-1., 0., 5., 10.]), rng.choice([-1., 0., 5., 10.]), rng.choice([0., 25., 100., 1000.]))
            a.write(cfg+0xe0c, '<3B', rng.choice([0, 1, 5, 255]), rng.choice([0, 1, 2, 3]), rng.choice([0, 1, 3, 10, 255]))
            a.write(cfg+0xe0f, '<2B', rng.choice([0, 3, 10, 255]), rng.choice([0, 1, 3, 255]))
            a.write(cfg+0xe11, '<5B', *[rng.choice([0, 1, 3, 5, 127, 128, 255]) for _ in range(4)], rng.randrange(5))
            before = bytes(a.uc.mem_read(obj, a.heap-obj))
            for r, trace in zip(runtimes, traces):
                trace.clear()
                r.uc.mem_write(obj, before)
                r.call(0x5e6be8, obj, track)
            self.assertEqual(traces[0], traces[1], (case, stats))
            self.assertEqual(bytes(a.uc.mem_read(obj, a.heap-obj)),
                             bytes(runtimes[1].uc.mem_read(obj, a.heap-obj)), case)
        self.assertGreater(stats['promoted'], 0)
        self.assertEqual(set(stats['overrides']), {'keep', 'low-history', 'streak'})
        self.assertEqual(set(stats['reasons']), {'kind', 'age', 'evidence', 'other-class', 'proximity', 'contrast', 'area', 'palm-check'})

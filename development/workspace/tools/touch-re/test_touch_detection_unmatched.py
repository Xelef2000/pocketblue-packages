import os
import random
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
class DetectionUnmatchedTests(unittest.TestCase):
    def test_traversal_and_callback_changes(self):
        from stock_runtime import StockRuntime
        from reference_touch_detection_unmatched_hook import install_reference_touch_detection_unmatched
        from unicorn import UC_HOOK_CODE, arm64_const as arm
        runtimes = [StockRuntime(os.environ['DUO2_STOCK_LIBRARY']) for _ in range(2)]
        traces = [[], []]
        analyzed = [0]
        for r, trace in zip(runtimes, traces):
            obj = r.alloc(0x16640)
            def callback(uc, address, size, unused, r=r, trace=trace):
                args = tuple(uc.reg_read(getattr(arm, 'UC_ARM64_REG_X'+str(i))) for i in range(2 if address == 0xc2a820 else 3))
                trace.append((address, args))
                r.write(args[1]+0x3c, '<I', analyzed[0] if address == 0xc2a820 else args[2])
                # The loop uses its entry count, not a count changed by callbacks.
                r.write(obj+0x16521, '<B', (r.read(obj+0x16521, '<B')[0]+1)&255)
                uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))
            for address in (0xc2a820, 0xc2a6f0):
                r.uc.hook_add(UC_HOOK_CODE, callback, begin=address, end=address)
        stats = install_reference_touch_detection_unmatched(runtimes[1])
        rng = random.Random(2026110843)
        a = runtimes[0]
        for case in range(3000):
            a.uc.mem_write(obj, rng.randbytes(a.heap-obj))
            analyzed[0] = rng.choice([0, 1, 2, 3, 4, 5])
            a.write(obj+0x16521, '<B', rng.randrange(49))
            for i in range(48):
                track = obj+0xf3e0+i*0x25c
                a.write(track+0x3c, '<I', 0 if i == 47 else rng.randrange(7))
                a.write(track+0x47, '<B', rng.choice([0, 0, 1, 2]))
                a.write(track+0x41, '<B', rng.randrange(3))
            before = bytes(a.uc.mem_read(obj, a.heap-obj))
            results = []
            for r, trace in zip(runtimes, traces):
                trace.clear()
                r.uc.mem_write(obj, before)
                r.call(0x5de180, obj)
                results.append(r.uc.reg_read(arm.UC_ARM64_REG_X0))
            self.assertEqual(results[0], results[1], case)
            self.assertEqual(traces[0], traces[1], case)
            self.assertEqual(bytes(a.uc.mem_read(obj, a.heap-obj)),
                             bytes(runtimes[1].uc.mem_read(obj, a.heap-obj)), case)
        self.assertEqual(set(stats['actions']), {'free', 'keep', 'close', 'analyze'})
        self.assertGreater(stats['after_analysis'], 0)
        self.assertGreater(stats['exhausted'], 0)

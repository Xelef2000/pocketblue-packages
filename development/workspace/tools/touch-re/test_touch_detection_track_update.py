import os
import random
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
class DetectionTrackUpdateTests(unittest.TestCase):
    def test_complete_memory_and_callback(self):
        from stock_runtime import StockRuntime
        from reference_touch_detection_track_update_hook import install_reference_touch_detection_track_update
        from unicorn import UC_HOOK_CODE, arm64_const as arm
        runtimes = [StockRuntime(os.environ['DUO2_STOCK_LIBRARY']) for _ in range(2)]
        traces = [[], []]
        for r, trace in zip(runtimes, traces):
            obj, track, blob, cfg, frame = [r.alloc(n) for n in (0x19610, 0x270, 0xc0, 16, 16)]
            def callback(uc, address, size, unused, r=r, trace=trace):
                trace.append(tuple(uc.reg_read(reg) for reg in (arm.UC_ARM64_REG_X0, arm.UC_ARM64_REG_X1)))
                r.write(track+0x25b, '<B', 73)
                uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))
            r.uc.hook_add(UC_HOOK_CODE, callback, begin=0xc2a920, end=0xc2a920)
        stats = install_reference_touch_detection_track_update(runtimes[1])
        rng = random.Random(2026110839)
        a = runtimes[0]
        for case in range(5000):
            a.uc.mem_write(obj, rng.randbytes(a.heap-obj))
            a.write(obj+0x19600, '<Q', cfg)
            a.write(obj+0x16538, '<Q', frame)
            a.write(obj+0xf3de, '<B', rng.randrange(4))
            a.write(cfg, '<f', rng.choice([0., .1, .5, 1., 1.5]))
            a.write(track+0x259, '<B', rng.randrange(10))
            a.write(track+0x2c, '<H', rng.choice([0, 1, 2, 65534, 65535]))
            a.write(track+0x252, '<H', rng.randrange(3))
            a.write(track+0x258, '<B', rng.randrange(3))
            a.write(blob+0x49, '<B', rng.randrange(3))
            a.write(blob+0x38, '<H', rng.choice([0, 1, 2, 65535]))
            for ptr in [track+x for x in (0, 4, 0x18, 0x50, 0x54, 0x240, 0x244, 0x248, 0x24c)]+[blob+x for x in (0x24, 0x28, 0x2c)]:
                a.write(ptr, '<f', rng.choice([0., -0., 1., -1., rng.uniform(-1000, 1000)]))
            before = bytes(a.uc.mem_read(obj, a.heap-obj))
            for r, trace in zip(runtimes, traces):
                trace.clear()
                r.uc.mem_write(obj, before)
                r.call(0x5e7a28, obj, track, blob)
            self.assertEqual(traces[0], traces[1], case)
            self.assertEqual(bytes(a.uc.mem_read(obj, a.heap-obj)),
                             bytes(runtimes[1].uc.mem_read(obj, a.heap-obj)), case)
        self.assertEqual(set(stats['paths']), {'hold', 'direct', 'smooth'})

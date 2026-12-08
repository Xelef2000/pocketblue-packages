import os
import random
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
class DetectionTrackOpenTests(unittest.TestCase):
    def test_complete_open(self):
        from stock_runtime import StockRuntime
        from reference_touch_detection_track_open_hook import install_reference_touch_detection_track_open
        from unicorn import UC_HOOK_CODE, arm64_const as arm
        runtimes = [StockRuntime(os.environ['DUO2_STOCK_LIBRARY']) for _ in range(2)]
        traces = [[], []]
        for r, trace in zip(runtimes, traces):
            obj, blob, cfg, frame = [r.alloc(n) for n in (0x19610, 0xc0, 32, 16)]
            def callback(uc, address, size, unused, r=r, trace=trace):
                args = tuple(uc.reg_read(reg) for reg in (arm.UC_ARM64_REG_X0, arm.UC_ARM64_REG_X1, arm.UC_ARM64_REG_X2))
                trace.append(args)
                r.write(args[1]+0x3c, '<I', args[2])
                r.write(args[1]+0x5b, '<B', 173)
                uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))
            r.uc.hook_add(UC_HOOK_CODE, callback, begin=0xc2a6f0, end=0xc2a6f0)
        stats = install_reference_touch_detection_track_open(runtimes[1])
        rng = random.Random(2026110841)
        a = runtimes[0]
        for case in range(5000):
            a.uc.mem_write(obj, rng.randbytes(a.heap-obj))
            a.write(obj+0x16608, '<Q', cfg)
            a.write(obj+0x16538, '<Q', frame)
            a.write(obj+0xf3de, '<B', rng.randrange(4))
            slot = rng.randrange(49)
            for i in range(48):
                a.write(obj+0xf41c+i*0x25c, '<I', 0 if i >= slot and (i == slot or rng.randrange(2)) else rng.randrange(1, 6))
            index = rng.randrange(256)
            a.write(blob+0x4c, '<B', index)
            a.write(blob+0x40, '<B', rng.randrange(7))
            a.write(blob+0x49, '<B', rng.randrange(3))
            a.write(blob+0x38, '<H', rng.choice([0, 1, 2, 65535]))
            a.write(obj+0xc590+index*4, '<f', rng.choice([0., -0., 1., -1., 10.]))
            a.write(cfg+12, '<f', rng.choice([0., -0., 1., -1., 10.]))
            before = bytes(a.uc.mem_read(obj, a.heap-obj))
            for r, trace in zip(runtimes, traces):
                trace.clear()
                r.uc.mem_write(obj, before)
                r.call(0x5e71ec, obj, blob)
            self.assertEqual(traces[0], traces[1], case)
            self.assertEqual(bytes(a.uc.mem_read(obj, a.heap-obj)),
                             bytes(runtimes[1].uc.mem_read(obj, a.heap-obj)), case)
        for key in ('full', 'rejected', 'opened'):
            self.assertGreater(stats[key], 0, key)
        self.assertEqual(set(stats['slots']), set(range(48)))

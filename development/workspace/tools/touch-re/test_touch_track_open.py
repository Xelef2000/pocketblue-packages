import os
import random
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
class TrackOpenOracleTests(unittest.TestCase):
    def test_admission_slots_callbacks_and_lists(self):
        from stock_runtime import StockRuntime
        from reference_touch_track_open_hook import install_reference_touch_track_open
        from unicorn import UC_HOOK_CODE, arm64_const as arm
        runtimes = [StockRuntime(os.environ['DUO2_STOCK_LIBRARY']) for _ in range(2)]
        traces = [[], []]
        closure = [0]
        for r, trace in zip(runtimes, traces):
            obj, report, cfg, nodes, frame = [r.alloc(n) for n in (0x2740, 64, 64, 0x800, 64)]
            def callback(uc, address, size, unused, r=r, trace=trace):
                args = tuple(uc.reg_read(getattr(arm, 'UC_ARM64_REG_X'+str(i))) for i in range(7 if address == 0xc2a0d0 else 3))
                trace.append((address, args))
                r.write(obj+0x10, '<B', (r.read(obj+0x10, '<B')[0]+7)&255)
                if address == 0xc2a0d0:
                    r.write(args[0]+0xd4, '<I', 1)
                    r.write(args[0]+0x190, '<Q', 0)
                    r.write(obj+0x11, '<B', (r.read(obj+0x11, '<B')[0]+9)&255)
                    r.write(obj+0x1a, '<H', (r.read(obj+0x1a, '<H')[0]+3)&65535)
                else:
                    uc.reg_write(arm.UC_ARM64_REG_X0, closure[0])
                uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))
            for address in (0xc2a0d0, 0xc2a0b0):
                r.uc.hook_add(UC_HOOK_CODE, callback, begin=address, end=address)
        stats = install_reference_touch_track_open(runtimes[1])
        rng = random.Random(2026110833)
        for case in range(5000):
            a = runtimes[0]
            a.uc.mem_write(obj, rng.randbytes(a.heap-obj))
            count = rng.choice([0, 1, 19, 20, 255])
            enabled = rng.choice([0, 0, 1, 2])
            free = rng.randrange(22)
            if case < 20:
                count, enabled, free = 0, 1, case
            a.write(obj+0x10, '<B', count)
            a.write(report+0x29, '<B', enabled)
            a.write(obj+0x1a, '<H', rng.choice([0, 1, 65530, 65531, 65532, 65533, 65534, 65535]))
            a.write(obj+0x26e8, '<Q', cfg)
            a.write(obj+0x26f0, '<f', rng.choice([-1., 0., 1., 5., 10.]))
            a.write(cfg+0x18, '<2f', 100., 200.)
            a.write(obj+0x2708, '<2B', rng.randrange(3), rng.randrange(3))
            a.write(report, '<2f', rng.choice([-1., 0., 1., 5., 10., 50., 95., 100.]), rng.choice([-1., 0., 1., 5., 10., 100., 195., 200.]))
            for i in range(20):
                a.write(obj+0xf4+i*0x1f0, '<I', 0 if i == free else rng.randrange(1,5))
            length = rng.randrange(5)
            a.write(obj, '<Q', nodes if length else 0)
            for i in range(4):
                a.write(nodes+i*0x200+0x190, '<Q', nodes+(i+1)*0x200 if i+1 < length else 0)
            closure[0] = rng.choice([0, 1, 2, 255, 256, 257])
            source, mode = rng.randrange(256), rng.randrange(256)
            for close in (False, True):
                before = bytes(a.uc.mem_read(obj, a.heap-obj))
                for r, trace in zip(runtimes, traces):
                    trace.clear()
                    r.uc.mem_write(obj, before)
                    if close:
                        r.call(0x5c6284, obj, obj+0x20, frame)
                    else:
                        r.call(0x5c5ed0, obj, report, source, mode)
                self.assertEqual(traces[0], traces[1], (case, close))
                self.assertEqual(bytes(runtimes[0].uc.mem_read(obj, a.heap-obj)),
                                 bytes(runtimes[1].uc.mem_read(obj, a.heap-obj)), (case, close))
        self.assertEqual(set(stats['slots']), set(range(20)))
        self.assertEqual(set(stats['reasons']), {'enabled', 'left', 'right', 'top', 'bottom', 'disabled', 'interior', 'capacity', 'no-slot'})
        self.assertGreater(stats['closed'], 0)

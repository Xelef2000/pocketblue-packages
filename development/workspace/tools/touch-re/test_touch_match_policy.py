import os
import random
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
class MatchPolicyOracleTests(unittest.TestCase):
    def test_complete_routing_and_state(self):
        from stock_runtime import StockRuntime
        from reference_touch_match_policy_hook import install_reference_touch_match_policy, read_policy
        from touch_match_policy import match_threshold
        import struct
        from reference_touch_velocity_hook import put_float
        from unicorn import UC_HOOK_CODE, arm64_const as arm
        runtimes = [StockRuntime(os.environ['DUO2_STOCK_LIBRARY']) for _ in range(2)]
        traces = [[], []]
        closure = [0]
        for r, trace in zip(runtimes, traces):
            obj, track, report, frame, cfg, extra, groups = [r.alloc(n) for n in (0x2720, 0x200, 64, 64, 64, 16, 800)]
            def callback(uc, address, size, unused, r=r, trace=trace):
                count = 4 if address == 0xc29eb0 else 3
                args = tuple(uc.reg_read(getattr(arm, 'UC_ARM64_REG_X'+str(i))) for i in range(count))
                trace.append((address, args))
                if address == 0xc2a0b0:
                    r.write(obj+0x10, '<B', (r.read(obj+0x10, '<B')[0]+7)&255)
                    uc.reg_write(arm.UC_ARM64_REG_X0, closure[0])
                elif address == 0xc2a0f0:
                    r.write(obj+0x11, '<B', (r.read(obj+0x11, '<B')[0]+9)&255)
                else:
                    r.write(report+0x30, '<I', 0x12345678)
                uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))
            for address in (0xc2a0b0, 0xc2a0f0, 0xc29eb0):
                r.uc.hook_add(UC_HOOK_CODE, callback, begin=address, end=address)
        stats = install_reference_touch_match_policy(runtimes[1])
        probing = [False]
        def stop_threshold(uc, address, size, unused):
            if probing[0]:
                uc.emu_stop()
        runtimes[0].uc.hook_add(UC_HOOK_CODE, stop_threshold, begin=0x5c63a4, end=0x5c63a4)
        rng = random.Random(2026110832)
        for case in range(5000):
            source = rng.choice([0, 1, 2, 3, 4, 5, 0xffffffff])
            squared = rng.choice([0., 1., 25., 100., rng.uniform(0, 1e5)])
            closure[0] = rng.choice([0, 1, 2, 255, 256, 257])
            a = runtimes[0]
            a.uc.mem_write(obj, rng.randbytes(a.heap-obj))
            a.write(obj+8, '<Q', groups)
            a.write(obj+0x26f8, '<2Q', cfg, extra)
            a.write(obj+0x26f4, '<f', rng.choice([0., 1., 5., 20.]))
            a.write(obj+0x18, '<2B', rng.randrange(3), rng.randrange(3))
            a.write(cfg+0x14, '<2f', rng.choice([0., 1., 5., 10., 100.]), rng.choice([0., 5., 20.]))
            a.write(extra, '<f', rng.choice([0., 1., 10.]))
            a.write(track+0xf8, '<f', rng.choice([0., 1., 5., 10., 100.]))
            a.write(track+0xd4, '<I', rng.randrange(5))
            a.write(track+0xdb, '<B', rng.choice([0, 1, 2, 5, 255]))
            a.write(track+0x4c, '<f', rng.choice([0., -0., -10., 5., 100.]))
            a.write(frame, '<B', rng.randrange(3))
            a.write(frame+0x24, '<f', rng.choice([0., .01, .1, 1.]))
            for ptr in (track+0x18, report):
                a.write(ptr, '<2f', *[rng.choice([0., 1., 3., 4., 5., rng.uniform(-100,100)]) for _ in range(2)])
            for ptr in (track+0x155, report+0x29):
                a.write(ptr, '<B', rng.choice([0, 0, 1, 2]))
            state = read_policy(a, obj, track, report, frame, source, squared)
            put_float(a.uc, arm.UC_ARM64_REG_S0, squared)
            probing[0] = True
            a.call(0x5c62cc, obj, track, report, frame, source, stop_at=0x5c63a4)
            probing[0] = False
            expected_bits = struct.unpack('<I', struct.pack('<f', match_threshold(state)))[0]
            self.assertEqual(a.uc.reg_read(arm.UC_ARM64_REG_S1), expected_bits, (case, source, 'threshold'))
            before = bytes(a.uc.mem_read(obj, a.heap-obj))
            for r, trace in zip(runtimes, traces):
                trace.clear()
                r.uc.mem_write(obj, before)
                put_float(r.uc, arm.UC_ARM64_REG_S0, squared)
                r.call(0x5c62cc, obj, track, report, frame, source)
            self.assertEqual(traces[0], traces[1], (case, source))
            self.assertEqual(bytes(runtimes[0].uc.mem_read(obj, a.heap-obj)),
                             bytes(runtimes[1].uc.mem_read(obj, a.heap-obj)), (case, source))
        self.assertEqual(set(stats['gates']), {'accepted', 'primary-rejected', 'secondary-rejected'})
        self.assertEqual(set(stats['actions']), {'account', 'add', 'close', 'close-open', 'open', 'none'})
        self.assertGreater(stats['closed'], 0)
        self.assertGreater(stats['added'], 0)

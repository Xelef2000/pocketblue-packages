import os
import random
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
class UnmatchedOracleTests(unittest.TestCase):
    def test_routing_callbacks_and_memory(self):
        from stock_runtime import StockRuntime
        from reference_touch_track_unmatched_hook import install_reference_touch_track_unmatched
        from unicorn import UC_HOOK_CODE, arm64_const as arm
        runtimes = [StockRuntime(os.environ['DUO2_STOCK_LIBRARY']) for _ in range(2)]
        traces = [[], []]
        closure, length = [0], [0]
        for r, trace in zip(runtimes, traces):
            obj, cfg, frame, detected = [r.alloc(n) for n in (0x2720, 64, 64, 64)]
            tracks = [r.alloc(0x200) for _ in range(4)]
            reports = [r.alloc(64) for _ in range(5)]
            def callback(uc, address, size, unused, r=r, trace=trace):
                def reg(i):
                    return uc.reg_read(getattr(arm, 'UC_ARM64_REG_X'+str(i)))
                if address == 0xc29ea0:
                    uc.reg_write(arm.UC_ARM64_REG_X0, length[0])
                elif address == 0xc29e70:
                    uc.reg_write(arm.UC_ARM64_REG_X0, reports[reg(1)])
                else:
                    count = 5 if address == 0xc29e90 else 4 if address == 0xc29eb0 else 3
                    args = tuple(reg(i) for i in range(count))
                    distance = uc.reg_read(arm.UC_ARM64_REG_S0) if address == 0xc29e90 else None
                    trace.append((address, args, distance))
                    if address == 0xc2a0b0:
                        r.write(obj+0x10, '<B', (r.read(obj+0x10, '<B')[0]+7)&255)
                        uc.reg_write(arm.UC_ARM64_REG_X0, closure[0])
                    elif address == 0xc2a0f0:
                        r.write(obj+0x11, '<B', (r.read(obj+0x11, '<B')[0]+9)&255)
                    elif address == 0xc29e90:
                        r.write(args[2]+0x2c, '<B', 1)
                    else:
                        r.write(args[1]+0x30, '<I', 0x12345678)
                uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))
            for address in (0xc29ea0, 0xc29e70, 0xc29e90, 0xc2a0b0, 0xc2a0f0, 0xc29eb0):
                r.uc.hook_add(UC_HOOK_CODE, callback, begin=address, end=address)
        stats = install_reference_touch_track_unmatched(runtimes[1])
        rng = random.Random(2026110838)
        a = runtimes[0]
        for case in range(5000):
            a.uc.mem_write(obj, rng.randbytes(a.heap-obj))
            closure[0] = rng.choice([0, 1, 2, 255, 256, 257])
            length[0] = rng.randrange(6)
            a.write(obj, '<2Q', rng.choice([0, tracks[0], tracks[0]]), cfg)
            a.write(obj+0x26e0, '<Q', detected)
            a.write(obj+0x10, '<2B', rng.choice([0, 1, 4, 255]), rng.choice([0, 0, 1, 254, 255]))
            a.write(cfg+0x2d, '<B', rng.choice([0, 1, 2]))
            for i, track in enumerate(tracks):
                a.write(track+0x190, '<Q', tracks[i+1] if i < 3 else 0)
                a.write(track+0x108, '<B', rng.choice([0, 0, 1, 2]))
                a.write(track+0xd4, '<I', rng.choice([0, 1, 2, 3, 4, 5, 6, 0xffffffff]))
                a.write(track+0x20, '<2f', rng.randrange(-5, 6), rng.randrange(-5, 6))
                a.write(track+0x155, '<B', rng.choice([0, 0, 1, 2]))
            for report in reports:
                a.write(report, '<2f', rng.randrange(-5, 6), rng.randrange(-5, 6))
                a.write(report+0x2c, '<2B', rng.choice([0, 0, 1, 2]), rng.choice([0, 1, 1, 2]))
                a.write(report+0x29, '<B', rng.choice([0, 0, 1, 2]))
            for address, args in ((0x5c6118, (obj, frame)), (0x5c6fa4, (obj, tracks[0], reports[0], frame))):
                before = bytes(a.uc.mem_read(obj, a.heap-obj))
                for r, trace in zip(runtimes, traces):
                    trace.clear()
                    r.uc.mem_write(obj, before)
                    r.call(address, *args)
                self.assertEqual(traces[0], traces[1], (case, hex(address)))
                self.assertEqual(bytes(a.uc.mem_read(obj, a.heap-obj)),
                                 bytes(runtimes[1].uc.mem_read(obj, a.heap-obj)), (case, hex(address)))
        for key, count in stats.items():
            self.assertGreater(count, 0, key)

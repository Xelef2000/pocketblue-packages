import os
import random
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
class AssignmentApplyOracleTests(unittest.TestCase):
    def test_routing_order_and_complete_memory(self):
        from stock_runtime import StockRuntime
        from reference_touch_assignment_apply_hook import install_reference_touch_assignment_apply
        from unicorn import UC_HOOK_CODE, arm64_const as arm
        runtimes = [StockRuntime(os.environ['DUO2_STOCK_LIBRARY']) for _ in range(2)]
        traces = [[], []]
        for r, trace in zip(runtimes, traces):
            obj, cfg, inputs, tracks, blobs, marks = [r.alloc(n) for n in (0x36000, 0x900, 112, 32, 32, 1024)]
            def callback(uc, address, size, unused, r=r, trace=trace):
                args = tuple(uc.reg_read(reg) for reg in (arm.UC_ARM64_REG_X0, arm.UC_ARM64_REG_X1, arm.UC_ARM64_REG_X2))
                trace.append((address, args[:3 if address == 0xc2a900 else 2]))
                # Deterministic callback effects; native leaf semantics are covered by replays.
                if address == 0xc2a900:
                    r.write(args[1]+0x47, '<B', 1)
                else:
                    r.write(args[0]+0xf427, '<B', 1)
                    # Exercise index changes by callbacks, including post-open clearing.
                    row = uc.reg_read(arm.UC_ARM64_REG_X28)
                    r.write(tracks+row, '<B', (args[1]-args[0]-0xca58)//0xb0 % 4)
                uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))
            for address in (0xc2a900, 0xc2a910):
                r.uc.hook_add(UC_HOOK_CODE, callback, begin=address, end=address)
        stats = install_reference_touch_assignment_apply(runtimes[1])
        rng = random.Random(2026110830)
        for case in range(1200):
            rows, count = rng.choice([0, 1, 2, 4, 8]), rng.choice([0, 1, 2, 4, 8])
            stride = max(rows, count)+2
            a = runtimes[0]
            a.uc.mem_write(obj, rng.randbytes(a.heap-obj))
            a.write(obj+0x16608, '<Q', cfg)
            a.write(cfg+0x8dc, '<2f', rng.choice([0., 1., 5., 100.]), rng.choice([0., 5., 100.]))
            for offset in (0x16521, 0xf3df):
                a.write(obj+offset, '<B', rng.choice([0, 1, 2]))
            a.write(inputs+0x18, '<Q', marks)
            a.write(inputs+0x61, '<B', count)
            a.uc.mem_write(tracks, bytes(rng.choice([0, 1, 2, 3, 255]) for _ in range(32)))
            a.uc.mem_write(blobs, bytes(rng.randrange(8) for _ in range(32)))
            a.uc.mem_write(marks, bytes(rng.choice([0, 0, 0, 1, 2, 255]) for _ in range(1024)))
            for i in range(8):
                for ptr in (obj+0xf3e0+i*0x25c, obj+0xca7c+i*0xb0):
                    a.write(ptr, '<2f', *[rng.choice([0., 1., 3., 4., 5., rng.uniform(-200, 200)]) for _ in range(2)])
            before = bytes(a.uc.mem_read(obj, a.heap-obj))
            for r, trace in zip(runtimes, traces):
                trace.clear()
                r.uc.mem_write(obj, before)
                r.write(0xd2e278, '<3B', rows, count, stride)
                r.write(0xd2e290, '<B', 1)
                r.call(0x5e58dc, obj, inputs, tracks, blobs)
            self.assertEqual(traces[0], traces[1], case)
            self.assertEqual(bytes(runtimes[0].uc.mem_read(obj, a.heap-obj)),
                             bytes(runtimes[1].uc.mem_read(obj, a.heap-obj)), case)
        for key in ('update', 'open', 'replace', 'deactivate'):
            self.assertGreater(stats[key], 0, key)

import os
import random
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
class GroupAssignmentOracleTests(unittest.TestCase):
    def test_ordered_action_arguments_and_state(self):
        from stock_runtime import StockRuntime
        from reference_touch_group_assignment_hook import install_reference_touch_group_assignment
        from unicorn import UC_HOOK_CODE, arm64_const as arm
        runtimes = [StockRuntime(os.environ['DUO2_STOCK_LIBRARY']) for _ in range(2)]
        traces = [[], []]
        for r, trace in zip(runtimes, traces):
            obj, group, indices, frame, track_indices, tracks, reports, marks = [r.alloc(n) for n in (80, 16, 32, 64, 32, 0x4000, 0x1000, 1024)]
            def callback(uc, address, size, unused, r=r, trace=trace):
                args = tuple(uc.reg_read(getattr(arm, 'UC_ARM64_REG_X'+str(i))) for i in range(5))
                count = {0xc29e70:2, 0xc29eb0:4, 0xc29e90:5, 0xc29f20:3}[address]
                trace.append((address, args[:count], uc.reg_read(arm.UC_ARM64_REG_S0) if address == 0xc29e90 else None))
                if address == 0xc29e70:
                    uc.reg_write(arm.UC_ARM64_REG_X0, reports+args[1]*64)
                else:
                    r.write(tracks, '<I', r.read(tracks, '<I')[0]+1)
                uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))
            for address in (0xc29e70, 0xc29eb0, 0xc29e90, 0xc29f20):
                r.uc.hook_add(UC_HOOK_CODE, callback, begin=address, end=address)
        stats = install_reference_touch_group_assignment(runtimes[1])
        rng = random.Random(2026110831)
        for case in range(1200):
            nt, nd = rng.choice([0, 1, 2, 4, 8]), rng.choice([0, 1, 2, 4, 8])
            n, stride = max(nt, nd), max(nt, nd)+2
            a = runtimes[0]
            a.uc.mem_write(obj, rng.randbytes(a.heap-obj))
            a.write(obj+0x30, '<2Q', reports, tracks)
            a.write(group+1, '<2B', nd, nt)
            a.write(tracks, '<I', 0)
            a.uc.mem_write(indices, bytes(rng.randrange(16) for _ in range(32)))
            a.uc.mem_write(track_indices, bytes(rng.randrange(16) for _ in range(32)))
            a.uc.mem_write(marks, bytes(rng.choice([0, 0, 1, 2, 255]) for _ in range(1024)))
            for i in range(16):
                a.write(tracks+i*0x1f0+0x40, '<2f', rng.uniform(-200,200), rng.uniform(-200,200))
                a.write(reports+i*64, '<2f', rng.uniform(-200,200), rng.uniform(-200,200))
            before = bytes(a.uc.mem_read(obj, a.heap-obj))
            for r, trace in zip(runtimes, traces):
                trace.clear()
                r.uc.mem_write(obj, before)
                r.write(0xd2e278, '<3B', n, n, stride)
                r.write(0xd2e280, '<Q', marks)
                r.write(0xd2e290, '<B', 1)
                r.call(0x5c0008, obj, group, indices, frame, track_indices)
            self.assertEqual(traces[0], traces[1], case)
            self.assertEqual(bytes(runtimes[0].uc.mem_read(obj, a.heap-obj)), bytes(runtimes[1].uc.mem_read(obj, a.heap-obj)), case)
        for key in ('unassigned', 'open', 'close', 'match'):
            self.assertGreater(stats[key], 0, key)

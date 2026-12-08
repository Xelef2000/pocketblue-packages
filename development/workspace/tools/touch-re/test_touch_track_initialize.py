import os
import random
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
class TrackInitializeOracleTests(unittest.TestCase):
    def test_fields_and_callback_order(self):
        from stock_runtime import StockRuntime
        from reference_touch_track_initialize_hook import install_reference_touch_track_initialize
        from unicorn import UC_HOOK_CODE, arm64_const as arm
        runtimes = [StockRuntime(os.environ['DUO2_STOCK_LIBRARY']) for _ in range(2)]
        traces = [[], []]
        irregular = [0]
        for r, trace in zip(runtimes, traces):
            obj, report, matching, small, managers, manager, mapping, block = [r.alloc(n) for n in (0x210, 80, 128, 32, 32, 0x500, 16, 4096)]
            def callback(uc, address, size, unused, r=r, trace=trace):
                arg = uc.reg_read(arm.UC_ARM64_REG_X0)
                trace.append((address, arg))
                if address == 0xc28f00:
                    uc.reg_write(arm.UC_ARM64_REG_X0, arg+0x488)
                else:
                    # Exercise post-callback field reads while preserving initial copies.
                    r.write(report+0x30, '<B', (r.read(report+0x30, '<B')[0]+1)&255)
                    r.write(obj+0x109, '<B', 0x73)
                    uc.reg_write(arm.UC_ARM64_REG_X0, irregular[0])
                uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))
            for address in (0xc28f00, 0xc2a0a0):
                r.uc.hook_add(UC_HOOK_CODE, callback, begin=address, end=address)
        stats = install_reference_touch_track_initialize(runtimes[1])
        rng = random.Random(2026110834)
        for case in range(5000):
            a = runtimes[0]
            a.uc.mem_write(obj, rng.randbytes(a.heap-obj))
            a.uc.mem_write(obj+0x110, bytes(48))
            if case % 2:
                a.write(mapping, '<2Q', block, 0)
                a.write(obj+0x110, '<6Q', mapping, mapping, mapping+8, mapping+16, 0,
                        rng.choice([0, 1, 511, 512]))
            a.write(obj+0x198, '<I', rng.randrange(4))
            a.write(managers, '<4Q', *([manager]*4))
            a.write(report+0x14, '<I', rng.choice([0, 1, 125, 126, 127, 128, 129, 65535, rng.randrange(2**32)]))
            a.write(report+0x22, '<H', rng.choice([0, 1, 5, 254, 255, 256, 65535]))
            irregular[0] = rng.choice([0, 1, 2, 255, 256, 257])
            args = [rng.choice([0, 1, 2, 5, 255, 256, 257, rng.randrange(2**32)]) for _ in range(5)]
            before = bytes(a.uc.mem_read(obj, a.heap-obj))
            for r, trace in zip(runtimes, traces):
                trace.clear()
                r.uc.mem_write(obj, before)
                r.write(0xd2e3d0, '<Q', matching)
                r.write(0xd2e3c8, '<Q', small)
                r.write(0xd2e270, '<Q', managers)
                r.call(0x5ca55c, obj, report, *args)
            self.assertEqual(traces[0], traces[1], case)
            left = bytes(runtimes[0].uc.mem_read(obj, a.heap-obj))
            right = bytes(runtimes[1].uc.mem_read(obj, a.heap-obj))
            if left != right:
                differences = [hex(i) for i,(x,y) in enumerate(zip(left,right)) if x != y]
                self.fail((case, args, differences[:30]))
        self.assertGreater(stats['small'], 0)
        self.assertLess(stats['small'], 5000)
        self.assertGreater(stats['initial_small'], stats['small'])
        self.assertGreater(stats['irregular'], 0)

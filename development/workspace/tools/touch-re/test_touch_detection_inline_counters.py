import os
import random
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
class DetectionInlineCountersTests(unittest.TestCase):
    def test_bounded_state_and_live_register(self):
        from stock_runtime import StockRuntime
        from reference_touch_detection_inline_counters_hook import install_reference_touch_detection_inline_counters
        from unicorn import UC_HOOK_CODE, arm64_const as arm
        runtimes = [StockRuntime(os.environ['DUO2_STOCK_LIBRARY']) for _ in range(2)]
        for r in runtimes:
            obj = r.alloc(0x16640)
            def stop(uc, address, size, unused):
                uc.emu_stop()
            r.uc.hook_add(UC_HOOK_CODE, stop, begin=0x5df968, end=0x5df968)
        stats = install_reference_touch_detection_inline_counters(runtimes[1])
        rng = random.Random(2026110848)
        a = runtimes[0]
        for case in range(5000):
            a.uc.mem_write(obj, rng.randbytes(a.heap-obj))
            slot, index = rng.randrange(48), rng.randrange(10)
            track = obj+slot*0x25c+0xf3e0
            kind = rng.choice([0, 1, 2, 3, 4, 5, 6, 0xffffffff])
            reported = rng.choice([0, 1, 2, 255, 0xffffffff, 0x100000000])
            a.write(track+0x259, '<B', index)
            a.write(track+0x78+index*0x30, '<I', kind)
            for off in (0x250, 0x252, 0x34):
                a.write(track+off, '<H', rng.choice([0, 1, 2, 65534, 65535]))
            before = bytes(a.uc.mem_read(obj, a.heap-obj))
            for r in runtimes:
                r.uc.mem_write(obj, before)
                r.write(0x50ff058, '<Q', track+0x259)
                for i,v in ((20,obj),(22,slot),(26,0x25c),(14,0x30),(25,reported),(15,0)):
                    r.uc.reg_write(getattr(arm, 'UC_ARM64_REG_X'+str(i)),v)
                r.call(0x5dff94, stop_at=0x5df968)
                self.assertEqual(r.uc.reg_read(arm.UC_ARM64_REG_X15), 0xf414)
            self.assertEqual(bytes(a.uc.mem_read(obj, a.heap-obj)),
                             bytes(runtimes[1].uc.mem_read(obj, a.heap-obj)), case)
        self.assertEqual(set(stats['kinds']), {0, 1, 2, 3, 4, 5, 6, 0xffffffff})
        self.assertGreater(stats['reported'], 0)

import os
import random
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
class DetectionLifecycleTests(unittest.TestCase):
    def test_helpers_complete_memory(self):
        from stock_runtime import StockRuntime
        from reference_touch_detection_lifecycle_hook import install_reference_touch_detection_lifecycle
        runtimes = [StockRuntime(os.environ['DUO2_STOCK_LIBRARY']) for _ in range(2)]
        for r in runtimes:
            obj, track = [r.alloc(n) for n in (0x16640, 0x270)]
        stats = install_reference_touch_detection_lifecycle(runtimes[1])
        rng = random.Random(2026110842)
        a = runtimes[0]
        for case in range(5000):
            a.uc.mem_write(obj, rng.randbytes(a.heap-obj))
            a.write(track+0x3c, '<I', rng.choice([0, 1, 2, 3, 4, 5, 0xffffffff]))
            a.write(obj+0x16520, '<2B', rng.choice([0, 1, 2, 254, 255]), rng.choice([0, 1, 2, 254, 255]))
            index = rng.randrange(10)
            a.write(track+0x259, '<B', index)
            a.write(track+index*0x30+0x78, '<I', rng.choice([0, 1, 2, 3, 4, 5, 6, 0xffffffff]))
            for off in (0x250, 0x252, 0x34):
                a.write(track+off, '<H', rng.choice([0, 1, 2, 65534, 65535]))
            for address, value in ((0x5e119c, rng.choice([0, 1, 2, 3, 4, 5, 0xffffffff])),
                                   (0x5e2758, rng.choice([0, 1, 2, 255, 256, 257])),
                                   (0x5db158, rng.getrandbits(32))):
                before = bytes(a.uc.mem_read(obj, a.heap-obj))
                for r in runtimes:
                    r.uc.mem_write(obj, before)
                    r.call(address, obj, track, value)
                self.assertEqual(bytes(a.uc.mem_read(obj, a.heap-obj)),
                                 bytes(runtimes[1].uc.mem_read(obj, a.heap-obj)), (case, hex(address)))
        self.assertEqual(stats, dict(status=5000, counters=5000, types=5000, native_logging=0))

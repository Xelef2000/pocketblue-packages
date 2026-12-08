import os
import random
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
class DetectionOtfcTests(unittest.TestCase):
    def test_whole_memory(self):
        from stock_runtime import StockRuntime
        from reference_touch_detection_otfc_hook import install_reference_touch_detection_otfc
        runtimes = [StockRuntime(os.environ['DUO2_STOCK_LIBRARY']) for _ in range(2)]
        for r in runtimes:
            obj, track, cfg = [r.alloc(n) for n in (0x16640, 0x270, 32)]
        stats = install_reference_touch_detection_otfc(runtimes[1])
        rng = random.Random(2026110840)
        a = runtimes[0]
        for case in range(5000):
            a.uc.mem_write(obj, rng.randbytes(a.heap-obj))
            a.write(obj+0x16610, '<Q', cfg)
            a.write(cfg+10, '<H', rng.randrange(3))
            a.write(cfg, '<f', rng.choice([0., 1., 25., 100., 10000.]))
            a.write(cfg+13, '<B', rng.choice([0, 1, 2, 254, 255]))
            a.write(track+0x1c, '<2f', rng.choice([0., 1., 3., 5., -5.]), rng.choice([0., 1., 4., -5.]))
            a.write(track+0x48, '<I', rng.choice([0, 1, 1, 2, 0xffffffff]))
            a.write(track+0x4c, '<B', rng.choice([0, 1, 2, 254, 255]))
            before = bytes(a.uc.mem_read(obj, a.heap-obj))
            for r in runtimes:
                r.uc.mem_write(obj, before)
                r.call(0x5e4ee4, obj, track)
            self.assertEqual(bytes(a.uc.mem_read(obj, a.heap-obj)),
                             bytes(runtimes[1].uc.mem_read(obj, a.heap-obj)), case)
        self.assertEqual(set(stats['paths']), {'disabled', 'moving', 'settled', 'waiting', 'stationary', 'started'})

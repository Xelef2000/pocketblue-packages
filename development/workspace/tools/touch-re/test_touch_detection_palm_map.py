import os
import random
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
class DetectionPalmMapTests(unittest.TestCase):
    def test_lookup_and_conversion(self):
        from stock_runtime import StockRuntime
        from reference_touch_detection_palm_map_hook import install_reference_touch_detection_palm_map
        from unicorn import arm64_const as arm
        runtimes = [StockRuntime(os.environ['DUO2_STOCK_LIBRARY']) for _ in range(2)]
        for r in runtimes:
            obj, track, cfg, frame = [r.alloc(n) for n in (0x19650, 0x270, 0xea0, 16)]
        stats = install_reference_touch_detection_palm_map(runtimes[1])
        rng = random.Random(2026110845)
        a = runtimes[0]
        for case in range(5000):
            a.uc.mem_write(obj, rng.randbytes(a.heap-obj))
            a.uc.mem_write(obj+0xaf80, bytes(rng.choice([0, 0, 1, 2]) for _ in range(0x15f0)))
            a.write(obj+0x16608, '<Q', cfg)
            a.write(obj+0x16538, '<Q', frame)
            a.write(obj+0x16530, '<B', rng.choice([0, 1, 1, 2]))
            a.write(obj+0x19638, '<B', rng.choice([0, 0, 0, 1, 2]))
            a.write(cfg+0xe94, '<B', rng.randrange(3))
            a.write(cfg+0xe92, '<B', rng.randrange(8))
            a.write(frame+8, '<B', rng.randrange(3))
            a.write(obj+0x1652e, '<B', rng.choice([0, 1, 2, 3, 63, 64, 65, 255]))
            a.write(obj+0x16524, '<2H', 30, 60)
            index = rng.randrange(10)
            a.write(track+0x259, '<B', index)
            a.write(track+0x60+index*0x30, '<2f', *[rng.choice([float('nan'), float('inf'), -float('inf'), -1., -0., 0., .99, 29.99, 30., 59.99, 60., 4294967296., rng.uniform(0, 60)]) for _ in range(2)])
            before = bytes(a.uc.mem_read(obj, a.heap-obj))
            results = []
            for r in runtimes:
                r.uc.mem_write(obj, before)
                r.call(0x5e10a8, obj, track)
                results.append(r.uc.reg_read(arm.UC_ARM64_REG_X0))
            self.assertEqual(results[0], results[1], case)
            self.assertEqual(bytes(a.uc.mem_read(obj, a.heap-obj)),
                             bytes(runtimes[1].uc.mem_read(obj, a.heap-obj)), case)
        for key, count in stats.items():
            self.assertGreater(count, 0, key)

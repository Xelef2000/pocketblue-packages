import os
import random
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
class DetectionTransitionTests(unittest.TestCase):
    def test_direct_and_history(self):
        from stock_runtime import StockRuntime
        from reference_touch_detection_transition_hook import install_reference_touch_detection_transition
        from unicorn import arm64_const as arm
        runtimes = [StockRuntime(os.environ['DUO2_STOCK_LIBRARY']) for _ in range(2)]
        for r in runtimes:
            obj, track, blob, cfg, region = [r.alloc(n) for n in (0x16640, 0x270, 0xc0, 0x1100, 16)]
            r.write(r.symbol('_ZGVZN25TouchProcessingSharedData8InstanceEvE8instance'), '<B', 1)
        stats = install_reference_touch_detection_transition(runtimes[1])
        rng = random.Random(2026110846)
        a = runtimes[0]
        for case in range(10000):
            a.uc.mem_write(obj, rng.randbytes(a.heap-obj))
            a.write(obj+0x16608, '<Q', cfg)
            a.write(obj+0xc588, '<Q', region)
            a.write(region, '<5B', rng.choice([0, 1, 1, 2]), 0, 20, 0, 20)
            a.write(track, '<2f', rng.randrange(-1, 22), rng.randrange(-1, 22))
            a.write(obj+0x16580, '<B', rng.randrange(3))
            a.write(blob+0x48, '<B', rng.randrange(3))
            a.write(cfg+0x8f2, '<b', rng.choice([-128, -5, 0, 5, 127]))
            index, current, target = rng.randrange(10), rng.randrange(6), rng.randrange(4)
            a.write(track+0x259, '<B', index)
            a.write(track+0x78+index*0x30, '<I', current)
            a.write(track+0x2c, '<H', rng.choice([0, 1, 2, 3, 9, 10, 11, 65535]))
            selected = cfg+current*0xc0+target*0x30
            for off in (0x900, 0x914):
                a.write(selected+off, '<4i', *[rng.choice([-2147483648, -10, 0, 5, 10, 2147483647]) for _ in range(4)])
            a.write(selected+0x924, '<h', rng.choice([-32768, -10, 0, 5, 20, 32767]))
            a.write(selected+0x926, '<b', rng.choice([-128, -5, 0, 5, 127]))
            a.write(selected+0x927, '<B', rng.choice([0, 1, 2, 3, 10, 11, 254, 255]))
            a.write(selected+0x929, '<B', rng.randrange(3))
            a.write(selected+0x92a, '<B', rng.choice([0, 1, 2, 255]))
            for ptr in [track+8]+[track+0x68+i*0x30 for i in range(10)]:
                a.write(ptr, '<4f', *[rng.choice([-1e10, -128., -5., 0., 5., 20., 127., 1e10, rng.uniform(-50, 100)]) for _ in range(4)])
            before = bytes(a.uc.mem_read(obj, a.heap-obj))
            for address in (0x5e64bc, 0x5e674c):
                results = []
                for r in runtimes:
                    r.uc.mem_write(obj, before)
                    r.call(address, obj, track, blob, target)
                    results.append(r.uc.reg_read(arm.UC_ARM64_REG_X0))
                self.assertEqual(results[0]&1, results[1], (case, hex(address), current, target))
                self.assertEqual(bytes(a.uc.mem_read(obj, a.heap-obj)),
                                 bytes(runtimes[1].uc.mem_read(obj, a.heap-obj)), case)
        self.assertGreater(stats['accepted_direct'], 0)
        self.assertGreater(stats['accepted_history'], 0)

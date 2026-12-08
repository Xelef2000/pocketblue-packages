import os
import random
import unittest
from touch_ccl_scan import scan, sample_cutoff


class CclScanTests(unittest.TestCase):
    def test_unsigned_cutoff_and_early_stop(self):
        self.assertEqual(sample_cutoff(2., 0., 1.), 0)
        self.assertEqual(sample_cutoff(3., 0., 1.), 0xffffffff)
        cleared, visited = [], []
        result = scan((0, 0, 2, 2), 4, 1, lambda x, y: cleared.append((x, y)),
                      lambda x, y: 1, lambda x, y: x,
                      lambda x, y, sample: visited.append((x, y)) or (7 if x == 1 else 0))
        self.assertEqual(result, 7)
        self.assertEqual(cleared, [(0, 0), (1, 0)])
        self.assertEqual(visited, cleared)


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
class CclScanOracleTests(unittest.TestCase):
    def test_full_memory_random_rectangles(self):
        from stock_runtime import StockRuntime
        from reference_touch_ccl_scan_hook import calculate
        r = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        obj, inp, heat, labels, pairs, blobs, cfg = (r.alloc(n) for n in
            (0x19640, 0x50, 288*16, 256, 128, 16*0xb0, 0x100))
        r.write(obj+0x16608, '<Q', cfg)
        rng = random.Random(2026110704)
        for i in range(2000):
            r.uc.mem_write(inp, bytes(0x50))
            r.write(inp, '<3Q', heat, labels, pairs)
            r.write(inp+0x20, '<Q', blobs)
            r.write(inp+0x28, '<f', rng.uniform(-.5, 1.2))
            r.write(inp+0x34, '<4H', 2, 2, rng.randrange(1, 12), rng.randrange(1, 12))
            r.write(inp+0x3c, '<h', -1)
            r.write(inp+0x3e, '<H', rng.randrange(1, 65))
            r.write(inp+0x42, '<H', rng.randrange(65536))
            r.write(inp+0x46, '<H', 16)
            r.write(inp+0x4a, '<3B', rng.randrange(3), rng.randrange(1, 17), rng.randrange(2))
            r.uc.mem_write(heat, rng.randbytes(288*16))
            r.uc.mem_write(obj, rng.randbytes(288*16))
            r.uc.mem_write(obj+0xf0fa, bytes(rng.randrange(3) for _ in range(256)))
            r.uc.mem_write(labels, bytes(256))
            r.uc.mem_write(pairs, rng.randbytes(128))
            r.uc.mem_write(blobs, bytes(16*0xb0))
            r.write(obj+0xc590, '<256f', *(rng.uniform(-.5, 1.) for _ in range(256)))
            r.write(cfg+8, '<f', rng.choice((-.5, 0., .5, 1.)))
            r.write(obj+0xf3cb, '<16b', -1, -1, 0, 1, 0, -1, -1, -1,
                    1, 1, 0, -1, 0, 1, 1, 1)
            areas = ((inp, 0x50), (labels, 256), (pairs, 128), (blobs, 16*0xb0), (obj+0xf3cb, 16))
            before = [bytes(r.uc.mem_read(p, n)) for p, n in areas]
            expected_return = calculate(r, obj, inp)
            expected = [bytes(r.uc.mem_read(p, n)) for p, n in areas]
            for (p, _), data in zip(areas, before):
                r.uc.mem_write(p, data)
            returned = r.call(0x5db5cc, obj, inp)
            self.assertEqual(returned, expected_return, ('return', i))
            for k, ((p, n), data) in enumerate(zip(areas, expected)):
                self.assertEqual(bytes(r.uc.mem_read(p, n)), data, ('area', i, k))

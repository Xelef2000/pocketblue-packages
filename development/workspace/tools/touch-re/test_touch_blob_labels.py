import os
import random
import unittest
from touch_blob_labels import resolve_labels


class LabelTests(unittest.TestCase):
    def test_transitive_pairs(self):
        table = resolve_labels(bytes(256), [(3, 4), (1, 2), (2, 3)], 4)
        self.assertEqual(table[1:5], bytes([1]*4))


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
class LabelOracleTests(unittest.TestCase):
    def test_random_pairs_and_blob_state(self):
        from stock_runtime import StockRuntime
        from reference_touch_blob_labels_hook import calculate
        r = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        obj, inp, blobs, roots, pairs, cfg = (r.alloc(n) for n in (0x19640, 0x50, 8*0xb0, 256, 64, 16))
        r.write(inp+0x10, '<3Q', pairs, roots, blobs)
        r.write(obj+0x16608, '<Q', cfg)
        r.write(inp+0x4b, '<B', 8)
        rng = random.Random(2026110608)
        areas = ((inp, 0x50), (blobs, 8*0xb0), (roots, 256), (pairs, 64))
        for i in range(2000):
            n = rng.randrange(1, 9)
            r.uc.mem_write(blobs, rng.randbytes(8*0xb0))
            for j in range(8):
                r.write(blobs+j*0xb0, '<8f', *(rng.uniform(-100, 100) for _ in range(8)))
                r.write(blobs+j*0xb0+0x38, '<H', rng.randrange(6))
                r.write(blobs+j*0xb0+0x40, '<2B', rng.choice((1, 4, 5)), rng.randrange(2))
            r.write(obj+0xc590, '<256f', *(rng.uniform(-1, 1) for _ in range(256)))
            r.write(cfg+0xc, '<f', rng.uniform(-1, 1))
            r.uc.mem_write(roots, bytes(256))
            count = rng.randrange(16)
            r.uc.mem_write(pairs, bytes(rng.randrange(1, n+1) for _ in range(64)))
            r.write(inp+0x3c, '<h', n-1)
            r.write(inp+0x40, '<H', count)
            r.write(inp+0x44, '<H', rng.randrange(10))
            r.write(inp+0x48, '<2B', n, 0)
            before = [bytes(r.uc.mem_read(p, size)) for p, size in areas]
            expected_return, _ = calculate(r, obj, inp)
            expected = [bytes(r.uc.mem_read(p, size)) for p, size in areas]
            for (p, _), data in zip(areas, before):
                r.uc.mem_write(p, data)
            returned = r.call(0x5db720, obj, inp)
            self.assertEqual(returned, expected_return)
            self.assertEqual([bytes(r.uc.mem_read(p, size)) for p, size in areas], expected, i)

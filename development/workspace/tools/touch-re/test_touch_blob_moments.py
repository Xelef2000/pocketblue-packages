import os
import random
import unittest
from touch_blob_moments import junction_moments, add_moments, union_bounds


class MomentTests(unittest.TestCase):
    def test_moments_and_union(self):
        self.assertEqual(junction_moments(2., 1., 0., 3, 4), (1., 1., 3., 4., 2., 4., 6., 8.))
        self.assertEqual(add_moments((1.,)*8, (2.,)*8), (3.,)*8)
        self.assertEqual(union_bounds((1, 2, 3, 4), (0, 3, 5, 7)), (0, 2, 5, 7))


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
class MomentOracleTests(unittest.TestCase):
    def test_add_and_merge_full_memory(self):
        from stock_runtime import StockRuntime
        from reference_touch_blob_moments_hook import add, merge
        r = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        obj, inp, blobs, roots = r.alloc(0x19640), r.alloc(0x50), r.alloc(4*0xb0), r.alloc(256)
        r.write(inp+0x20, '<Q', blobs)
        r.write(inp+0x18, '<Q', roots)
        r.write(inp+0x4b, '<B', 4)
        rng = random.Random(2026110606)
        for i in range(4000):
            r.uc.mem_write(blobs, rng.randbytes(4*0xb0))
            for j in range(4):
                r.write(blobs+j*0xb0, '<8f', *(rng.uniform(-1e4, 1e4) for _ in range(8)))
            label = i % 4+1
            sample = rng.randrange(256)
            x, y = rng.randrange(288), rng.randrange(288)
            r.write(obj+0xc590+4*sample, '<f', rng.uniform(-1., 2.))
            r.write(inp+0x28, '<f', rng.uniform(-1., 2.))
            before = bytes(r.uc.mem_read(blobs, 4*0xb0))
            add(r, obj, inp, label, x, y, sample)
            expected = bytes(r.uc.mem_read(blobs, 4*0xb0))
            r.uc.mem_write(blobs, before)
            r.call(0x5e4584, obj, inp, label, x, y, sample)
            self.assertEqual(bytes(r.uc.mem_read(blobs, 4*0xb0)), expected, ('add', i))
            r.write(roots+label, '<B', rng.randrange(6))
            before = bytes(r.uc.mem_read(blobs, 4*0xb0))
            expected_return = merge(r, inp, label)
            expected = bytes(r.uc.mem_read(blobs, 4*0xb0))
            r.uc.mem_write(blobs, before)
            returned = r.call(0x5e444c, obj, inp, label)
            self.assertEqual(returned, expected_return)
            self.assertEqual(bytes(r.uc.mem_read(blobs, 4*0xb0)), expected, ('merge', i))

    def test_creation_and_capacity_failures(self):
        from stock_runtime import StockRuntime
        from reference_touch_blob_moments_hook import create
        r = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        obj, inp, blobs, labels = r.alloc(0x19640), r.alloc(0x50), r.alloc(4*0xb0), r.alloc(256)
        r.write(inp+0x20, '<Q', blobs)
        r.write(inp+8, '<Q', labels)
        r.write(inp+0x46, '<H', 16)
        r.write(inp+0x4b, '<B', 4)
        rng = random.Random(2026110607)
        for i in range(3000):
            r.uc.mem_write(blobs, rng.randbytes(4*0xb0))
            r.uc.mem_write(labels, rng.randbytes(256))
            r.write(inp+0x3c, '<h', rng.choice((-2, -1, 0, 1, 2, 3, 32767)))
            r.write(inp+0x48, '<B', rng.randrange(256))
            r.write(inp+0x28, '<f', rng.uniform(-1., 2.))
            r.write(obj+0xc590, '<f', rng.uniform(-1., 2.))
            x, y = rng.randrange(16), rng.randrange(16)
            areas = ((inp, 0x50), (blobs, 4*0xb0), (labels, 256))
            before = [bytes(r.uc.mem_read(p, n)) for p, n in areas]
            expected_return = create(r, obj, inp, x, y, 0)
            expected = [bytes(r.uc.mem_read(p, n)) for p, n in areas]
            for (p, _), data in zip(areas, before):
                r.uc.mem_write(p, data)
            returned = r.call(0x5e47f8, obj, inp, x, y, 0)
            self.assertEqual(returned, expected_return)
            self.assertEqual([bytes(r.uc.mem_read(p, n)) for p, n in areas], expected, i)

import os
import random
import struct
import unittest
from touch_classifier_tree import inside_virtual_area


class VirtualAreaTests(unittest.TestCase):
    def test_inclusive_bounds_and_enable(self):
        self.assertTrue(inside_virtual_area((2., 4.), (1, 2, 3, 4, 5)))
        self.assertFalse(inside_virtual_area((2., 4.), (2, 2, 3, 4, 5)))
        self.assertFalse(inside_virtual_area((2., 4.), None))


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
class TreeOracleTests(unittest.TestCase):
    def test_random_paths(self):
        from stock_runtime import StockRuntime
        from reference_touch_classifier_tree_hook import calculate
        r = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        obj, blob, cfg, region = r.alloc(0x19640), r.alloc(0xb0), r.alloc(0xd00), r.alloc(5)
        r.write(obj+0x16608, '<Q', cfg)
        r.write(r.symbol('_ZGVZN25TouchProcessingSharedData8InstanceEvE8instance'), '<B', 1)
        rng = random.Random(2026110605)
        paths = set()
        for i in range(5000):
            r.uc.mem_write(blob, rng.randbytes(0xb0))
            r.write(obj+0xc588, '<Q', region if i % 5 else 0)
            r.write(region, '<5B', 1, 0, 20, 0, 20)
            r.write(blob+0x24, '<2f', rng.uniform(-1, 21), rng.uniform(-1, 21))
            r.write(blob+0x30, '<4H', 1, 1, rng.randrange(1, 12), rng.randrange(1, 12))
            r.write(blob+0x38, '<H', i % 10)
            r.write(blob+0x48, '<7B', *(rng.randrange(3) for _ in range(7)))
            r.write(blob+0x4c, '<B', 0)
            r.write(blob+0x8c, '<2f', rng.uniform(0, 10), rng.uniform(0, 10))
            r.write(blob+0x9e, '<H', rng.randrange(10))
            r.write(blob+0x9a, '<B', 2)
            r.write(blob+0x9c, '<B', 2)
            r.write(blob+0xa0, '<4f', *(rng.uniform(-10, 10) for _ in range(4)))
            r.write(obj+0x16580, '<B', i % 3)
            r.write(obj+0xc590, '<f', rng.uniform(0, 10))
            r.write(cfg+0x880, '<f2B', 5., 8, 8)
            r.write(cfg+0x8d0, '<2f', 2., 3.)
            for j in range(3):
                low = rng.choice((-1., 5., 11.))
                r.write(cfg+0x888+j*24, '<5f2B', low, 11., low, 11., low, 0, 10)
            r.write(cfg+0xc86, '<B', rng.randrange(256))
            r.write(cfg+0xc60, '<4i', *(rng.randrange(-1000, 1000) for _ in range(4)))
            expected = bytearray(r.uc.mem_read(blob, 0xb0))
            scores, path = calculate(r, obj, blob)
            paths.update(path)
            struct.pack_into('<4f', expected, 0xa0, *scores)
            r.call(0x5ddb68, obj, blob)
            self.assertEqual(bytes(r.uc.mem_read(blob, 0xb0)), bytes(expected), (i, path))
        self.assertEqual(paths, {'penalty', 'small', 'thumb-0', 'thumb-1', 'thumb-2', 'virtual'})

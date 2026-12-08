import os
import random
import struct
import unittest
from touch_classifier_input import classifier_input


class ClassifierInputTests(unittest.TestCase):
    def test_order_masks_and_sentinel(self):
        values, masks = classifier_input(7, range(6), (1., 2., 100.), [2]*10, [4]*10, 4)
        self.assertEqual(values, [7., 1., 3., 5., 0., 2., 4., 1., 2., 100.])
        self.assertEqual(masks, [6]*9+[1])


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
class ClassifierInputOracleTests(unittest.TestCase):
    def test_random_features_and_masks(self):
        from stock_runtime import StockRuntime
        from reference_touch_classifier_input_hook import calculate
        r = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        obj, blob, cfg, out, masks = r.alloc(0x19640), r.alloc(0xb0), r.alloc(0x200), r.alloc(48), r.alloc(16)
        r.write(obj+0x16608, '<Q', cfg)
        rng = random.Random(2026110604)
        for i in range(3000):
            r.uc.mem_write(blob, rng.randbytes(0xb0))
            r.uc.mem_write(cfg, rng.randbytes(0x200))
            r.write(obj+0x16534, '<B', rng.randrange(256))
            r.write(blob+0x8c, '<3f', rng.uniform(-100, 100), rng.uniform(-100, 100),
                    100. if i % 3 == 0 else rng.uniform(-100, 100))
            r.uc.mem_write(out, bytes([0xa5])*48)
            r.uc.mem_write(masks, bytes([0xa5])*16)
            features, ignored = calculate(r, obj, blob)
            before = bytes(r.uc.mem_read(blob, 0xb0))
            r.call(0x5dc450, obj, blob, out, masks)
            self.assertEqual(bytes(r.uc.mem_read(out, 48)), struct.pack('<10f', *features)+bytes([0xa5])*8)
            self.assertEqual(bytes(r.uc.mem_read(masks, 16)), bytes(ignored)+bytes([0xa5])*6)
            self.assertEqual(bytes(r.uc.mem_read(blob, 0xb0)), before)

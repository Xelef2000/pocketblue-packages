import math
import os
import random
import struct
import unittest
from touch_geometry import f32
from touch_shape import shape_features


class ShapeTests(unittest.TestCase):
    def test_degenerate(self):
        self.assertEqual(shape_features(0., 0., 0., 1., 1, 1, math.atan), (0, 1., 1.))


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
class ShapeOracleTests(unittest.TestCase):
    def test_partial_native_block_blob_memory(self):
        from stock_runtime import StockRuntime
        from unicorn import arm64_const as arm
        from reference_touch_shape_hook import calculate
        r = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        blob, context = r.alloc(0xb0), r.alloc(0x100)
        rng = random.Random(2026110712)
        for i in range(6000):
            xx, yy = (f32(rng.uniform(.01, 100.)) for _ in range(2))
            xy = f32(rng.uniform(-.95, .95)*math.sqrt(xx*yy))
            if i % 8 == 0:
                xx, yy, xy = ((0., 0., 0.), (xx, xx, xy), (xx, 0., 0.),
                              (0., yy, 0.), (xx, yy, 0.))[(i//8) % 5]
            r.uc.mem_write(blob, rng.randbytes(0xb0))
            r.write(blob+0x10, '<f', rng.uniform(.01, 100.))
            r.write(blob+0x38, '<H', rng.randrange(100))
            r.write(context+0xbc, '<B', rng.randrange(3))
            r.uc.reg_write(arm.UC_ARM64_REG_X21, blob)
            r.uc.reg_write(arm.UC_ARM64_REG_X29, 0x50ff030)
            r.write(0x50ff028, '<Q', context)
            for index, value in ((8, 1.), (10, -4.), (15, -4.), (13, xx), (14, yy), (12, xy)):
                r.uc.reg_write(getattr(arm, f'UC_ARM64_REG_S{index}'), struct.unpack('<I', struct.pack('<f', value))[0])
            before = bytes(r.uc.mem_read(blob, 0xb0))
            calculate(r)
            expected = bytes(r.uc.mem_read(blob, 0xb0))
            r.uc.mem_write(blob, before)
            r.call(0x5da4f8, stop_at=0x5da150)
            self.assertEqual(bytes(r.uc.mem_read(blob, 0xb0)), expected, (i, xx, yy, xy))


    def test_roundoff_negative_discriminant_matches_native_nan_bits(self):
        from stock_runtime import StockRuntime
        from unicorn import arm64_const as arm
        from reference_touch_shape_hook import calculate
        r=StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        blob,context=r.alloc(0xb0),r.alloc(0x100)
        r.write(blob+0x10,'<f',11.922015190124512)
        r.write(blob+0x38,'<H',49)
        r.write(context+0xbc,'<B',1)
        r.uc.reg_write(arm.UC_ARM64_REG_X21,blob)
        r.uc.reg_write(arm.UC_ARM64_REG_X29,0x50ff030)
        r.write(0x50ff028,'<Q',context)
        for index,value in ((8,1.),(10,-4.),(15,-4.),(13,45.44993209838867),
                            (14,45.44993591308594),(12,-1.1920928955078125e-07)):
            r.uc.reg_write(getattr(arm,f'UC_ARM64_REG_S{index}'),struct.unpack('<I',struct.pack('<f',value))[0])
        before=bytes(r.uc.mem_read(blob,0xb0))
        calculate(r)
        expected=bytes(r.uc.mem_read(blob,0xb0))
        self.assertTrue(math.isnan(r.read(blob+0x8c,'<f')[0]))
        r.uc.mem_write(blob,before)
        r.call(0x5da4f8,stop_at=0x5da150)
        self.assertEqual(bytes(r.uc.mem_read(blob,0xb0)),expected)

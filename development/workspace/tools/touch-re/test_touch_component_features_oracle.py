import os
import random
import unittest
from touch_component_features import topography_features


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'),'private oracle not supplied')
class ComponentFeaturesOracleTests(unittest.TestCase):
    def test_owned_topography_against_native(self):
        from stock_runtime import StockRuntime
        from reference_touch_ccl_scan_hook import ENCODING_OFFSET,ENCODING_STEP
        from reference_touch_blob_moments_hook import STEP,FLOOR
        r=StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        obj,heat,blob,cfg=(r.alloc(n) for n in (0x19640,288*16,0xb0,0x100))
        rng=random.Random(20261108119)
        vectors=((-1,-1,0,1),(0,-1,-1,-1),(1,1,0,-1),(0,1,1,1))
        failures=0
        for case in range(2000):
            r.uc.mem_write(obj,rng.randbytes(0x19640))
            r.uc.mem_write(heat,rng.randbytes(288*16))
            r.uc.mem_write(blob,rng.randbytes(0xb0))
            r.write(obj+0x16608,'<Q',cfg)
            r.write(obj+0x16634,'<3f',*(rng.uniform(-.2,.6) for _ in range(3)))
            r.write(cfg+8,'<2f',rng.uniform(-.5,.5),rng.uniform(-.5,.5))
            r.write(obj+0xc590,'<256f',*(rng.uniform(-.5,1.) for _ in range(256)))
            r.uc.mem_write(obj+0xf0fa,bytes(rng.randrange(3) for _ in range(256)))
            r.write(blob+0x30,'<4H',2,2,rng.randrange(2,13),rng.randrange(2,13))
            r.write(blob+0x41,'<B',rng.randrange(3))
            r.write(obj+0xf3cb,'<16b',*(v for vector in vectors for v in vector))
            if case==0:
                r.uc.mem_write(obj,bytes((x+y)%2 for y in range(16) for x in range(288)))
                r.uc.mem_write(obj+0xf0fa,bytes(range(256)))
                r.uc.mem_write(heat,bytes(288*16))
                r.write(obj+0xc590,'<256f',*([1.]*256))
                r.write(obj+0x16634,'<3f',.2,.2,.2)
                r.write(cfg+8,'<2f',.5,.5)
                r.write(blob+0x30,'<4H',2,2,12,12)
                r.write(blob+0x41,'<B',1)
            result=topography_features(levels=r.read(obj+0x16634,'<3f'),
                initial_features=[r.read(blob+0x98+i*2,'<2B') for i in range(3)],vectors=vectors,
                heat=bytes(r.uc.mem_read(heat,288*16)),heat_stride=288,
                parent_labels=bytes(r.uc.mem_read(obj,288*16)),parent_roots=bytes(r.uc.mem_read(obj+0xf0fa,256)),
                bounds=r.read(blob+0x30,'<4H'),target=r.read(blob+0x41,'<B')[0],
                signal_table=r.read(obj+0xc590,'<256f'),threshold=r.read(cfg+8,'<f')[0],
                signal_threshold=r.read(cfg+12,'<f')[0],encoding_offset=ENCODING_OFFSET,
                encoding_step=ENCODING_STEP,moment_step=STEP,moment_floor=FLOOR,
                diagonals=False,max_blobs=16,pair_capacity=240)
            self.assertEqual(r.call(0x5e3d28,obj,heat,blob),0,case)
            self.assertEqual(tuple(r.read(blob+0x98+i*2,'<2B') for i in range(3)),result.features,case)
            self.assertEqual(r.read(obj+0xf3cb,'<16b'),tuple(v for vector in result.vectors for v in vector),case)
            failures+=bool(result.scan_error)
        self.assertGreater(failures,0)

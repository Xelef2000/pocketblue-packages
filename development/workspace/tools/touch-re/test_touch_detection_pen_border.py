import os
import random
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'),'private oracle not supplied')
class DetectionPenBorderTests(unittest.TestCase):
    def test_whole_border_helper(self):
        from stock_runtime import StockRuntime
        from reference_touch_detection_pen_border_hook import install_reference_touch_detection_pen_border
        runtimes=[StockRuntime(os.environ['DUO2_STOCK_LIBRARY']) for _ in range(2)]
        for r in runtimes:obj,frame,cfg,track=[r.alloc(n) for n in (0x19650,0xb900,0x1000,0x25c)]
        stats=install_reference_touch_detection_pen_border(runtimes[1])
        rng=random.Random(2026110885);a=runtimes[0]
        for case in range(6000):
            a.uc.mem_write(obj,rng.randbytes(a.heap-obj))
            a.write(obj+0x16608,'<Q',cfg);a.write(cfg+0xe96,'<B',rng.randrange(3))
            a.write(obj+0x165d8,'<2B',rng.randrange(3),rng.randrange(3))
            a.write(obj+0x165e4,'<2H',rng.choice([0,8,72,65535]),rng.choice([0,8,39,65535]))
            a.write(obj+0x1960c,'<4f',1.,7.,2.,6.)
            a.write(frame+0xb7e0,'<H',rng.choice([0,90,180,270,360,65535]));a.write(frame+0xb7e2,'<B',rng.randrange(3))
            a.write(track,'<2f',rng.choice([-1.,1.,2.,6.,7.,8.,float('nan'),float('inf')]),rng.choice([-1.,1.,2.,6.,7.,8.,float('nan'),float('-inf')]))
            a.write(track+0x259,'<B',rng.randrange(10))
            before=bytes(a.uc.mem_read(obj,a.heap-obj))
            for r in runtimes:r.uc.mem_write(obj,before);r.call(0x5e83b8,obj,frame,track)
            self.assertEqual(bytes(a.uc.mem_read(obj,a.heap-obj)),bytes(runtimes[1].uc.mem_read(obj,a.heap-obj)),case)
        self.assertEqual(stats['calls'],6000);self.assertGreater(stats['rejected'],0)

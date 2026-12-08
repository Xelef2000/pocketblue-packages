import os
import random
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'),'private oracle not supplied')
class DetectionPeakComTests(unittest.TestCase):
    def test_complete_peak_center_memory(self):
        from stock_runtime import StockRuntime
        from reference_touch_detection_peak_com_hook import install_reference_touch_detection_peak_com
        runtimes=[StockRuntime(os.environ['DUO2_STOCK_LIBRARY']) for _ in range(2)]
        for r in runtimes:
            obj,track,output,heat=[r.alloc(n) for n in (0x19650,0x260,96,288*156)]
        stats=install_reference_touch_detection_peak_com(runtimes[1])
        rng=random.Random(2026110856)
        a=runtimes[0]
        for case in range(4000):
            a.uc.mem_write(obj,rng.randbytes(a.heap-obj))
            index=rng.randrange(48)
            blob=obj+0xca58+index*0xb0
            a.write(track+0x30,'<H',index)
            x,y=rng.randrange(275),rng.randrange(143)
            a.write(track+0x24,'<4H',x,y,x+rng.randrange(12),y+rng.randrange(12))
            a.write(blob+0x4e,'<B',rng.choice([0,1,2,3,8,9,10,255]))
            a.write(blob+0x41,'<B',1)
            a.uc.mem_write(obj+0xf0fa,bytes(rng.randrange(2) for _ in range(256)))
            a.write(obj+0xc590,'<256f',*[rng.choice([0.,.001,.01,.075,.1,.5,1.,10.]) for _ in range(256)])
            for i in range(9):
                a.write(blob+0x50+i*6,'<HHB',rng.choice([x,x+2,65535]),rng.choice([y,y+2,65535]),rng.choice([0,1,2,255]))
            before=bytes(a.uc.mem_read(obj,a.heap-obj))
            for r in runtimes:
                r.uc.mem_write(obj,before)
                r.call(0x5e0ce4,obj,track,output,heat)
            self.assertEqual(bytes(a.uc.mem_read(obj,a.heap-obj)),bytes(runtimes[1].uc.mem_read(obj,a.heap-obj)),case)
        for key in stats:
            self.assertGreater(stats[key],0,key)

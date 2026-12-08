import os
import random
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'),'private oracle not supplied')
class DetectionReportTests(unittest.TestCase):
    def test_complete_report_memory(self):
        from stock_runtime import StockRuntime
        from reference_touch_detection_report_hook import install_reference_touch_detection_report
        runtimes=[StockRuntime(os.environ['DUO2_STOCK_LIBRARY']) for _ in range(2)]
        for r in runtimes:
            obj,reports,count_ptr,position,cfg,region,row_table=[r.alloc(n) for n in (0x19650,256*0x34+16,16,16,0xe80,16,256)]
            r.write(r.symbol('_ZGVZN25TouchProcessingSharedData8InstanceEvE8instance'),'<B',1)
        stats=install_reference_touch_detection_report(runtimes[1])
        rng=random.Random(2026110855)
        a=runtimes[0]
        for case in range(6000):
            a.uc.mem_write(obj,rng.randbytes(a.heap-obj))
            a.write(obj+0x16608,'<Q',cfg)
            a.write(obj+0xc588,'<Q',region)
            a.write(obj+0xca28,'<Q',row_table)
            a.write(region,'<5B',rng.choice([0,1,1,2]),0,20,0,20)
            a.write(obj+0x16524,'<2H',rng.choice([1,10,20,156]),rng.choice([1,10,20,288]))
            a.write(obj+0x16532,'<H',rng.choice([0,1,2,255,65535]))
            a.write(cfg+0xe74,'<H',rng.choice([0,1,2,255,65535]))
            a.write(obj+0xf3de,'<B',rng.randrange(3))
            for off in (12,0xe6c,0xe70):
                a.write(cfg+off,'<f',rng.choice([0.,.075,.1,.15,.5,1.]))
            slot=rng.randrange(48)
            track=obj+0xf3e0+slot*0x25c
            a.write(track+0x259,'<B',rng.randrange(10))
            a.write(track+0x34,'<H',rng.choice([0,1,3,4,5,65535]))
            for ptr in [position]+[track+0x60+i*0x30 for i in range(10)]:
                a.write(ptr,'<2f',*[rng.choice([-1e10,-1.,-0.,0.,.49,.5,1.,19.,19.5,20.,155.,156.,287.,288.,1e10]) for _ in range(2)])
            strength_index=rng.randrange(256)
            a.write(obj+0xc590+strength_index*4,'<f',rng.choice([0.,.075,.1,.15,.5,1.]))
            a.write(count_ptr,'<B',rng.choice([0,1,10,33,255]))
            area=rng.randrange(65536)
            split=rng.choice([0,1,2,255])
            valid,history,peaks=rng.randrange(256),rng.choice(list(range(10))+[255,255]),rng.randrange(256)
            before=bytes(a.uc.mem_read(obj,a.heap-obj))
            for r in runtimes:
                r.uc.mem_write(obj,before)
                for off,value in ((0,valid),(8,history),(16,peaks)):
                    r.write(0x50ff000+off,'<Q',value)
                r.call(0x5e027c,obj,reports,slot,area,position,strength_index,count_ptr,split)
            self.assertEqual(bytes(a.uc.mem_read(obj,a.heap-obj)),bytes(runtimes[1].uc.mem_read(obj,a.heap-obj)),case)
        for key in ('calls','split','history','virtual'):
            self.assertGreater(stats[key],0,key)
        self.assertEqual(stats['native_fallback'],0)

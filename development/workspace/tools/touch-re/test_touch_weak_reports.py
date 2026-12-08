import os
import random
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'),'private oracle not supplied')
class WeakReportsTests(unittest.TestCase):
    def test_whole_weak_reports(self):
        from stock_runtime import StockRuntime
        from reference_touch_weak_reports_hook import install_reference_touch_weak_reports
        runtimes=[StockRuntime(os.environ['DUO2_STOCK_LIBRARY']) for _ in range(2)]
        for r in runtimes:obj,prepare,reports,cfg,thresholds,noise=[r.alloc(n) for n in (0xb0,32,16*0x34,1024,1024,512)];r.write(r.symbol('g_EosTraceLoggingSeverity'),'<i',0)
        stats=install_reference_touch_weak_reports(runtimes[1]);rng=random.Random(2026110899);a=runtimes[0]
        for case in range(5000):
            a.uc.mem_write(obj,rng.randbytes(a.heap-obj))
            a.write(obj,'<2Q',reports,thresholds);a.write(obj+0x50,'<Q',cfg);a.write(prepare,'<Q',noise)
            a.write(obj+0x3a,'<B',case%17);a.write(prepare+24,'<B',case%3)
            a.write(cfg,'<B',case%4);a.write(cfg+0x110,'<I',rng.choice([1,2,3,10,255,256]))
            a.write(obj+0x38,'<H',rng.choice([0,1,32768,65535]))
            a.write(thresholds,'<256f',*(rng.uniform(-10,100) for _ in range(256)))
            for i in range(16):
                report=reports+i*0x34;a.write(report+0x29,'<B',rng.randrange(3))
                a.write(report+4,'<f',rng.uniform(-5,100));a.write(report+12,'<f',rng.uniform(0,72))
            before=bytes(a.uc.mem_read(obj,a.heap-obj))
            for r in runtimes:r.uc.mem_write(obj,before);r.call(0x5b9c0c,obj,prepare)
            self.assertEqual(bytes(a.uc.mem_read(obj,a.heap-obj)),bytes(runtimes[1].uc.mem_read(obj,a.heap-obj)),case)
        self.assertEqual(stats['calls'],5000);self.assertEqual(stats['native_fallback'],0)
        for key,value in stats.items():
            if key!='native_fallback':self.assertGreater(value,0,key)

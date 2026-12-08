import os
import random
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'),'private oracle not supplied')
class SplitComposedTests(unittest.TestCase):
    def test_split_with_real_gap_helpers(self):
        from stock_runtime import StockRuntime
        from reference_touch_split_report_hook import install_reference_touch_split_report
        from reference_touch_gap_policy_hook import install_reference_touch_gap_policy
        runtimes=[StockRuntime(os.environ['DUO2_STOCK_LIBRARY']) for _ in range(2)]
        for r in runtimes:obj,track,report,keep,cfg=[r.alloc(n) for n in (0x2800,0x200,24,16,128)]
        split=install_reference_touch_split_report(runtimes[1]);gap=install_reference_touch_gap_policy(runtimes[1]);rng=random.Random(20261108112);a=runtimes[0]
        for case in range(6000):
            a.uc.mem_write(obj,rng.randbytes(a.heap-obj));a.write(obj+0x26e8,'<Q',cfg);a.write(obj+0x270c,'<2I',2,case%2);a.write(obj+0x2714,'<f',100.)
            a.write(cfg,'<6I',0,0,500,800,0,0);a.write(cfg+0x76,'<B',0)
            a.write(track+0x198,'<I',2);a.write(track+0x1a0,'<Q',cfg);a.write(track+0x1c6,'<HI',100,case%2)
            a.write(track+0x1c2,'<4B',*(rng.randrange(2) for _ in range(4)));a.write(track+0x188,'<B',rng.randrange(2));a.write(track+0x14c,'<I',case%3)
            a.write(track+0x38,'<2f',rng.uniform(0,15),rng.uniform(0,15));a.write(track+0x58,'<2f',rng.uniform(-20,20),rng.uniform(-20,20))
            a.write(report,'<2f',rng.choice([499.,500.,550.,600.,700.]),rng.choice([799.,800.,850.,900.,1000.]));a.write(report+20,'<B',case%2)
            before=bytes(a.uc.mem_read(obj,a.heap-obj))
            for r in runtimes:r.uc.mem_write(obj,before);r.call(0x5c6620,obj,report,track,case%2,(case+1)%2,keep)
            self.assertEqual(bytes(a.uc.mem_read(obj,a.heap-obj)),bytes(runtimes[1].uc.mem_read(obj,a.heap-obj)),case)
        for stats in (split,gap):
            for key,value in stats.items():self.assertGreater(value,0,key)

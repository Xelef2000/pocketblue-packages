import os
import random
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'),'private oracle not supplied')
class CoordinatePolicyTests(unittest.TestCase):
    def test_whole_coordinate_helpers(self):
        from stock_runtime import StockRuntime
        from reference_touch_coordinate_policy_hook import install_reference_touch_coordinate_policy
        runtimes=[StockRuntime(os.environ['DUO2_STOCK_LIBRARY']) for _ in range(2)]
        for r in runtimes:report,cfg,lengths,flag=[r.alloc(n) for n in (64,64,16,16)]
        stats=install_reference_touch_coordinate_policy(runtimes[1]);rng=random.Random(2026110898);a=runtimes[0]
        values=[-20.,-1.,-0.,0.,1.,10.,20.,40.,3.4e38,-3.4e38,float('nan'),float('inf'),float('-inf')]
        for case in range(6000):
            for address in (0x5ea960,0x5d5450,0x5d54b4):
                a.uc.mem_write(report,rng.randbytes(a.heap-report));a.write(report,'<2f',rng.choice(values),rng.choice(values))
                a.write(cfg,'<8f',*(rng.uniform(-5,20) for _ in range(8)))
                a.write(cfg+20,'<f',rng.choice([0.,1.,10.]));a.write(cfg+24,'<2f',10.,20.)
                if address==0x5ea960:a.write(cfg+32,'<B',case%256)
                elif address==0x5d5450:a.write(cfg+20,'<2B',case%3,(case//3)%3)
                else:a.write(cfg+24,'<B',case%3)
                a.write(lengths,'<2f',10.,20.)
                args=(cfg,report,flag) if address==0x5ea960 else (report,cfg) if address==0x5d5450 else (report,cfg,lengths,case%3,(case//3)%3)
                before=bytes(a.uc.mem_read(report,a.heap-report));returns=[]
                for r in runtimes:r.uc.mem_write(report,before);returns.append(r.call(address,*args))
                if address==0x5d54b4:self.assertEqual(returns[0],returns[1],case)
                self.assertEqual(bytes(a.uc.mem_read(report,a.heap-report)),bytes(runtimes[1].uc.mem_read(report,a.heap-report)),(case,hex(address)))
        self.assertEqual(set(stats['boundaries']),{0,1,2,3,4});self.assertGreater(stats['dropped'],0);self.assertGreater(stats['aspect_rejected'],0)

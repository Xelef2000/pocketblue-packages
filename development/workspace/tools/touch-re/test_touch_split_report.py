import os
import random
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'),'private oracle not supplied')
class SplitReportTests(unittest.TestCase):
    def test_whole_split_report(self):
        from stock_runtime import StockRuntime
        from reference_touch_split_report_hook import install_reference_touch_split_report
        from unicorn import UC_HOOK_CODE,arm64_const as arm
        runtimes=[StockRuntime(os.environ['DUO2_STOCK_LIBRARY']) for _ in range(2)];traces=[[],[]]
        for r,trace in zip(runtimes,traces):
            obj,track,report,keep,cfg,cfg2=[r.alloc(n) for n in (0x2800,0x200,24,16,128,128)]
            def callback(uc,address,size,unused,r=r,trace=trace):
                trace.append((address,uc.reg_read(arm.UC_ARM64_REG_X0),uc.reg_read(arm.UC_ARM64_REG_X1) if address==0xc2a110 else None,uc.reg_read(arm.UC_ARM64_REG_S0) if address==0xc2a110 else None))
                if address==0xc2a100:
                    r.write(obj+0x2710,'<I',case%2);r.write(report+4,'<f',float(case%900));r.write(obj+0x26e8,'<Q',cfg2)
                else:
                    r.write(obj+0x2710,'<I',(case//2)%2)
                    r.write(track+0x14c,'<I',case%3);r.write(track+0x188,'<B',(case//3)%3)
                    r.write(report+20,'<B',(case//7)%3)
                    uc.reg_write(arm.UC_ARM64_REG_X0,case%4)
                uc.reg_write(arm.UC_ARM64_REG_PC,uc.reg_read(arm.UC_ARM64_REG_LR))
            for address in (0xc2a100,0xc2a110):r.uc.hook_add(UC_HOOK_CODE,callback,begin=address,end=address)
        stats=install_reference_touch_split_report(runtimes[1]);rng=random.Random(20261108105);a=runtimes[0]
        for case in range(6000):
            a.uc.mem_write(obj,rng.randbytes(a.heap-obj));a.write(obj+0x26e8,'<Q',cfg)
            a.write(cfg+0x76,'<B',0 if case%5 else 1);a.write(obj+0x270c,'<2I',2 if case%7 else 1,case%2)
            for c in (cfg,cfg2):
                a.write(c,'<6I',100,200,rng.randrange(2**32) if case%11==0 else 300,400,100 if case%3 else 99,200)
            a.write(obj+0x2714,'<f',rng.choice([0.,-10.,100.,float('nan'),float('inf')]))
            a.write(report,'<2f',rng.choice([100.,500.,float('nan'),float('inf')]),500.)
            before=bytes(a.uc.mem_read(obj,a.heap-obj));axes=(case%3,(case//3)%3)
            for r,trace in zip(runtimes,traces):trace.clear();r.uc.mem_write(obj,before);r.call(0x5c6620,obj,report,track,*axes,keep)
            self.assertEqual(traces[0],traces[1],case)
            self.assertEqual(bytes(a.uc.mem_read(obj,a.heap-obj)),bytes(runtimes[1].uc.mem_read(obj,a.heap-obj)),case)
        for key,value in stats.items():self.assertGreater(value,0,key)

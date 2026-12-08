import os
import random
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'),'private oracle not supplied')
class FalseSplitTests(unittest.TestCase):
    def test_whole_false_separation(self):
        from stock_runtime import StockRuntime
        from reference_touch_false_split_hook import install_reference_touch_false_split
        from unicorn import UC_HOOK_CODE,arm64_const as arm
        runtimes=[StockRuntime(os.environ['DUO2_STOCK_LIBRARY']) for _ in range(2)];traces=[[],[]]
        for r,trace in zip(runtimes,traces):
            obj,group,indices,tracks,cfg,cfg2=[r.alloc(n) for n in (128,16,32,20*0x1f0,128,128)]
            def callback(uc,address,size,unused,r=r,trace=trace):
                track=uc.reg_read(arm.UC_ARM64_REG_X0);trace.append((track,uc.reg_read(arm.UC_ARM64_REG_X1)))
                r.write(obj+0x50,'<Q',cfg2);r.write(track+0x144,'<f',3.);r.write(track+0x104,'<B',255)
                r.write(group+2,'<B',case%7)
                uc.reg_write(arm.UC_ARM64_REG_PC,uc.reg_read(arm.UC_ARM64_REG_LR))
            r.uc.hook_add(UC_HOOK_CODE,callback,begin=0xc29f10,end=0xc29f10)
        stats=install_reference_touch_false_split(runtimes[1]);rng=random.Random(20261108108);a=runtimes[0]
        for case in range(6000):
            a.uc.mem_write(obj,rng.randbytes(a.heap-obj));a.write(obj+0x38,'<Q',tracks);a.write(obj+0x50,'<Q',cfg);a.write(obj+0x58,'<f',0.25)
            a.write(group+1,'<2B',case%9,(case//9)%9);a.uc.mem_write(indices,bytes(list(range(20))+list(range(12))))
            for c in (cfg,cfg2):a.write(c+0x10,'<f',rng.choice([0.,10.,100.,256.,float('nan')]));a.write(c+0x4c,'<f',rng.uniform(0,10));a.write(c+0x57,'<B',case%8)
            seq=rng.randrange(65536)
            for i in range(20):
                p=tracks+i*0x1f0;a.write(p+0xf4,'<I',rng.choice([0,2,3,4,5] if case%5 else [1]));a.write(p+0x11c,'<H',(seq+rng.randrange(-300,300))&65535)
                a.write(p+0x124,'<B',rng.randrange(6));a.write(p+0x118,'<f',rng.uniform(0,20));a.write(p+0x164,'<f',rng.uniform(0,20))
            before=bytes(a.uc.mem_read(obj,a.heap-obj));returns=[]
            for r,trace in zip(runtimes,traces):trace.clear();r.uc.mem_write(obj,before);returns.append(r.call(0x5bfe74,obj,group,seq,indices))
            self.assertEqual(returns[0],returns[1],case);self.assertEqual(traces[0],traces[1],case)
            self.assertEqual(bytes(a.uc.mem_read(obj,a.heap-obj)),bytes(runtimes[1].uc.mem_read(obj,a.heap-obj)),case)
        for key,value in stats.items():self.assertGreater(value,0,key)

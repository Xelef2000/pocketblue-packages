import os
import random
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'),'private oracle not supplied')
class FastSplitTests(unittest.TestCase):
    def test_whole_merged_report(self):
        from stock_runtime import StockRuntime
        from reference_touch_fast_split_hook import install_reference_touch_fast_split
        from unicorn import UC_HOOK_CODE,arm64_const as arm
        runtimes=[StockRuntime(os.environ['DUO2_STOCK_LIBRARY']) for _ in range(2)];traces=[[],[]]
        for r,trace in zip(runtimes,traces):
            obj,group,indices,track,frame,cfg,common,blobs=[r.alloc(n) for n in (128,16,16,0x200,64,128,128,8*64)]
            def callback(uc,address,size,unused,r=r,trace=trace):
                def reg(i):return uc.reg_read(getattr(arm,'UC_ARM64_REG_X'+str(i)))
                if address==0xc29e70:
                    trace.append((address,reg(0),reg(1)))
                    # Change loop count after entry; buffers remain valid.
                    r.write(group+1,'<B',(case//7)%5)
                    uc.reg_write(arm.UC_ARM64_REG_X0,blobs+(reg(1)%8)*64)
                elif address==0xc29e80:
                    trace.append((address,bytes(uc.mem_read(reg(0),52)),reg(1)))
                    uc.reg_write(arm.UC_ARM64_REG_S0,0x3f800000)
                else:
                    trace.append((address,reg(0),reg(1),bytes(uc.mem_read(reg(2),52)),reg(3),reg(4),uc.reg_read(arm.UC_ARM64_REG_S0)))
                    r.write(track+0x10,'<I',case)
                uc.reg_write(arm.UC_ARM64_REG_PC,uc.reg_read(arm.UC_ARM64_REG_LR))
            for address in (0xc29e70,0xc29e80,0xc29e90):r.uc.hook_add(UC_HOOK_CODE,callback,begin=address,end=address)
        stats=install_reference_touch_fast_split(runtimes[1]);rng=random.Random(20261108107);a=runtimes[0]
        for case in range(6000):
            a.uc.mem_write(obj,rng.randbytes(a.heap-obj));a.write(obj+0x30,'<4Q',blobs,track,cfg,common)
            a.write(group+1,'<2B',case%5,(case//5)%3);a.write(track+0x70,'<f',rng.choice([0.,1.,10.,float('nan'),float('inf')]))
            a.write(track+0x107,'<B',case%4);a.write(cfg+4,'<f',1.);a.write(cfg+9,'<B',5)
            a.uc.mem_write(indices,bytes(range(16)))
            for i in range(8):
                p=blobs+i*64;a.write(p,'<2f',rng.uniform(-100,100),rng.uniform(-100,100));a.write(p+0x22,'<H',case%7)
            before=bytes(a.uc.mem_read(obj,a.heap-obj));returns=[]
            for r,trace in zip(runtimes,traces):trace.clear();r.uc.mem_write(obj,before);returns.append(r.call(0x5bfc0c,obj,group,indices,track,frame))
            self.assertEqual(returns[0],returns[1],case);self.assertEqual(traces[0],traces[1],case)
            self.assertEqual(bytes(a.uc.mem_read(obj,a.heap-obj)),bytes(runtimes[1].uc.mem_read(obj,a.heap-obj)),case)
        for key,value in stats.items():self.assertGreater(value,0,key)

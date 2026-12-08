import os
import random
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'),'private oracle not supplied')
class SectionDispatchTests(unittest.TestCase):
    def test_whole_dispatch_with_mutable_handlers(self):
        from stock_runtime import StockRuntime
        from reference_touch_section_dispatch_hook import install_reference_touch_section_dispatch
        from unicorn import UC_HOOK_CODE,arm64_const as arm
        runtimes=[StockRuntime(os.environ['DUO2_STOCK_LIBRARY']) for _ in range(2)];traces=[[],[]]
        for r,trace in zip(runtimes,traces):
            obj,info,other,source,vtable=[r.alloc(n) for n in (0x7000,0xf000,0xf000,1024,128)]
            r.write(r.symbol('g_EosTraceLoggingSeverity'),'<I',0)
            def callback(uc,address,size,unused,r=r,trace=trace):
                this=uc.reg_read(arm.UC_ARM64_REG_X0);section=uc.reg_read(arm.UC_ARM64_REG_X1)
                if address==0xc29e70:
                    trace.append((address,this,section,bytes(uc.mem_read(section,4))))
                    r.write(obj+0x14,'<Q',other if case%2 else info)
                    if case%7==0:r.write(section,'<B',127)
                    if case%11==0:r.write(section+2,'<H',4)
                    uc.reg_write(arm.UC_ARM64_REG_X0,0x8000000f if case%13==0 else 0)
                else:
                    trace.append((address,this));r.write(obj+0x14,'<Q',info if case%2 else other);r.write(obj+12,'<I',17)
                uc.reg_write(arm.UC_ARM64_REG_PC,uc.reg_read(arm.UC_ARM64_REG_LR))
            for addr in (0xc29e70,0xc29220):r.uc.hook_add(UC_HOOK_CODE,callback,begin=addr,end=addr)
        stats=install_reference_touch_section_dispatch(runtimes[1]);rng=random.Random(20261108118);a=runtimes[0]
        for case in range(3000):
            a.uc.mem_write(obj,rng.randbytes(a.heap-obj));a.write(obj+0x14,'<Q',info);a.write(obj+0x6000,'<Q',vtable)
            for i in range(16):a.write(vtable+i*8,'<Q',0xc29e70)
            for i in range(129):a.write(obj+0x4b+i*16,'<2Q',(i%4)*8 if i%2 else 0xc29e70,0xc001 if i%2 else (i%3)*64)
            count=rng.choice([0,1,2,10,99,100,101,102,120])
            for i in range(128):a.write(source+i*4,'<BBH',rng.choice([0,1,2,3,127,128,129,255]) if case%5 else 1,0,0)
            before=bytes(a.uc.mem_read(obj,a.heap-obj));returns=[]
            for r,trace in zip(runtimes,traces):trace.clear();r.uc.mem_write(obj,before);returns.append(r.call(0x34cbb4,obj,count*4,source,case%3))
            self.assertEqual(returns[0],returns[1],case);self.assertEqual(traces[0],traces[1],case)
            self.assertEqual(bytes(a.uc.mem_read(obj,a.heap-obj)),bytes(runtimes[1].uc.mem_read(obj,a.heap-obj)),case)
        for key,value in stats.items():
            if key!='logging_fallback':self.assertGreater(value,0,key)

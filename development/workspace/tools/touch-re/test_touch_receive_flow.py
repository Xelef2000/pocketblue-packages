import os
import random
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'),'private oracle not supplied')
class ReceiveFlowTests(unittest.TestCase):
    def test_whole_receive_with_mutable_parser(self):
        from stock_runtime import StockRuntime
        from reference_touch_receive_flow_hook import install_reference_touch_receive_flow
        from unicorn import UC_HOOK_CODE,arm64_const as arm
        runtimes=[StockRuntime(os.environ['DUO2_STOCK_LIBRARY']) for _ in range(2)];traces=[[],[]]
        for r,trace in zip(runtimes,traces):
            obj,info,other,source,heat=[r.alloc(n) for n in (0x7000,0xf000,0xf000,128,2048)]
            r.write(r.symbol('g_EosTraceLoggingSeverity'),'<I',0)
            def callback(uc,address,size,unused,r=r,trace=trace):
                def reg(i):return uc.reg_read(getattr(arm,'UC_ARM64_REG_X'+str(i)))
                trace.append((address,tuple(reg(i) for i in range(1 if address==0xc29220 else 4)),bytes(uc.mem_read(obj+0x85b,8)),r.read(obj+12,'<I')[0],r.read(r.read(obj+0x14,'<Q')[0]+0xec9c,'<B')[0]))
                if address==0xc29220:r.write(obj+0x14,'<Q',other if case%2 else info)
                else:
                    r.write(obj+0x14,'<Q',other if case%3 else info);r.write(obj+12,'<I',case%4)
                    r.write(obj+0x1c,'<I',[0,1,2,3,256][case%5]);r.write(obj+0x20,'<2H',case%20,(case//20)%20)
                    uc.reg_write(arm.UC_ARM64_REG_X0,[0,0x80000017,0x8000000f,7][(case//5)%4])
                uc.reg_write(arm.UC_ARM64_REG_PC,uc.reg_read(arm.UC_ARM64_REG_LR))
            for addr in (0xc29220,0xc29230):r.uc.hook_add(UC_HOOK_CODE,callback,begin=addr,end=addr)
        stats=install_reference_touch_receive_flow(runtimes[1]);rng=random.Random(20261108117);a=runtimes[0]
        for case in range(4000):
            a.uc.mem_write(obj,rng.randbytes(a.heap-obj));a.write(obj+0x14,'<Q',info);a.write(obj+0x1c,'<I',case%3)
            for p in (info,other):
                for off in (0xd0e4,0x60,0x64):a.write(p+off,'<B',rng.randrange(3))
            before=bytes(a.uc.mem_read(obj,a.heap-obj));length=case%3;data=source if case%7 else 0;input_heat=0 if case%4==0 else heat if case%4==1 else info+0x2164 if case%4==2 else other+0x2164
            for r,trace in zip(runtimes,traces):trace.clear();r.uc.mem_write(obj,before);r.call(0x349d60,obj,length,data,input_heat,info,case%2)
            self.assertEqual(traces[0],traces[1],case);self.assertEqual(bytes(a.uc.mem_read(obj,a.heap-obj)),bytes(runtimes[1].uc.mem_read(obj,a.heap-obj)),case)
        for key,value in stats.items():
            if key!='logging_fallback':self.assertGreater(value,0,key)

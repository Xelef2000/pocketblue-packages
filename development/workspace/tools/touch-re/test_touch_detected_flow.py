import os
import random
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'),'private oracle not supplied')
class DetectedFlowTests(unittest.TestCase):
    def test_whole_detected_flow_with_mutating_callbacks(self):
        from stock_runtime import StockRuntime
        from reference_touch_detected_flow_hook import install_reference_touch_detected_flow
        from unicorn import UC_HOOK_CODE,arm64_const as arm
        runtimes=[StockRuntime(os.environ['DUO2_STOCK_LIBRARY']) for _ in range(2)];traces=[[],[]];mode=[0]
        for r,trace in zip(runtimes,traces):
            obj,prepare,reports,second,cfg,bounds=[r.alloc(n) for n in (0xb0,32,16*0x34,16*0x34,128,64)]
            def callback(uc,address,size,unused,r=r,trace=trace):
                argc={0xc29cb0:2,0xc29cc0:3,0xc29cd0:1,0xc29ce0:3,0xc29cf0:5,0xc29d00:2}[address]
                args=tuple(uc.reg_read(getattr(arm,'UC_ARM64_REG_X'+str(i))) for i in range(argc))
                trace.append((address,args,uc.reg_read(arm.UC_ARM64_REG_S0) if address==0xc29cb0 else None))
                if address==0xc29cb0:uc.reg_write(arm.UC_ARM64_REG_S0,0x3f800000+args[1]*0x800000)
                elif address==0xc29cc0:
                    r.write(args[2],'<B',mode[0]%3);r.write(obj+0x3a,'<B',mode[0]%13)
                elif address==0xc29cd0:r.write(obj+0x3a,'<B',mode[0]%11)
                elif address==0xc29ce0:r.write(args[0],'<2f',3.,4.)
                elif address==0xc29cf0:
                    r.write(obj,'<Q',second if len(trace)%2 else reports)
                    r.write(obj+0x3a,'<B',mode[0]%10)
                    uc.reg_write(arm.UC_ARM64_REG_X0,mode[0]%3)
                uc.reg_write(arm.UC_ARM64_REG_PC,uc.reg_read(arm.UC_ARM64_REG_LR))
            for address in (0xc29cb0,0xc29cc0,0xc29cd0,0xc29ce0,0xc29cf0,0xc29d00):r.uc.hook_add(UC_HOOK_CODE,callback,begin=address,end=address)
        stats=install_reference_touch_detected_flow(runtimes[1]);rng=random.Random(20261108101);a=runtimes[0]
        for case in range(4000):
            mode[0]=case;a.uc.mem_write(obj,rng.randbytes(a.heap-obj));a.write(prepare+8,'<Q',reports);a.write(prepare+16,'<B',case%17)
            a.write(obj+16,'<Q',cfg);a.write(obj+0x30,'<Q',cfg);a.write(obj+0x40,'<Q',bounds);a.write(cfg+0x4c,'<B',(case//3)%3)
            for base in (reports,second):
                for i in range(16):a.write(base+i*0x34,'<2f',1.,2.);a.write(base+i*0x34+0x2d,'<B',rng.randrange(3))
            before=bytes(a.uc.mem_read(obj,a.heap-obj))
            for r,trace in zip(runtimes,traces):trace.clear();r.uc.mem_write(obj,before);r.call(0x5b9764,obj,prepare)
            self.assertEqual(traces[0],traces[1],case)
            self.assertEqual(bytes(a.uc.mem_read(obj,a.heap-obj)),bytes(runtimes[1].uc.mem_read(obj,a.heap-obj)),case)
        for key,value in stats.items():self.assertGreater(value,0,key)

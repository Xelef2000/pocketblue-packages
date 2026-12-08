import os
import random
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'),'private oracle not supplied')
class ClassificationFlowTests(unittest.TestCase):
    def test_whole_classification_with_mutating_callbacks(self):
        from stock_runtime import StockRuntime
        from reference_touch_classification_flow_hook import install_reference_touch_classification_flow
        from unicorn import UC_HOOK_CODE,arm64_const as arm
        runtimes=[StockRuntime(os.environ['DUO2_STOCK_LIBRARY']) for _ in range(2)]
        traces=[[],[]]
        count=[0]
        for r,trace in zip(runtimes,traces):
            obj=r.alloc(0x19650)
            def callback(uc,address,size,unused,r=r,trace=trace):
                args=tuple(uc.reg_read(getattr(arm,'UC_ARM64_REG_X'+str(i))) for i in range(2 if address==0xc2a6e0 else 4))
                trace.append((address,args))
                if address==0xc2a6c0:
                    r.write(args[2],'<f',1.25);r.write(args[3],'<B',19)
                elif address==0xc2a6d0:
                    uc.mem_write(args[1]+0x80,bytes(uc.mem_read(args[2],16)))
                else:
                    r.write(obj+0xf3de,'<B',count[0])
                uc.reg_write(arm.UC_ARM64_REG_PC,uc.reg_read(arm.UC_ARM64_REG_LR))
            for address in (0xc2a6c0,0xc2a6d0,0xc2a6e0):r.uc.hook_add(UC_HOOK_CODE,callback,begin=address,end=address)
        stats=install_reference_touch_classification_flow(runtimes[1])
        rng=random.Random(2026110869)
        a=runtimes[0]
        for case in range(4000):
            a.uc.mem_write(obj,rng.randbytes(a.heap-obj))
            a.write(obj+0xf3de,'<B',rng.randrange(10))
            for i in range(48):
                blob=obj+0xca58+i*0xb0
                a.write(blob+0x41,'<B',0 if case%20==0 else rng.randrange(4))
                a.write(blob+0x40,'<B',rng.randrange(6))
                a.write(blob+0x32,'<H',rng.randrange(156))
                a.write(blob+0x36,'<H',rng.randrange(156))
            count[0]=rng.randrange(10)
            before=bytes(a.uc.mem_read(obj,a.heap-obj))
            returned=[]
            for r,trace in zip(runtimes,traces):
                trace.clear();r.uc.mem_write(obj,before)
                r.call(0x5da890,obj)
                returned.append(r.uc.reg_read(arm.UC_ARM64_REG_X0))
            self.assertEqual(returned[0],returned[1],case)
            self.assertEqual(traces[0],traces[1],case)
            self.assertEqual(bytes(a.uc.mem_read(obj,a.heap-obj)),bytes(runtimes[1].uc.mem_read(obj,a.heap-obj)),case)
        for key,value in stats.items():self.assertGreater(value,0,key)

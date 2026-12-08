import os
import random
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'),'private oracle not supplied')
class DetectionProcessTests(unittest.TestCase):
    def test_whole_process(self):
        from stock_runtime import StockRuntime
        from reference_touch_detection_process_hook import install_reference_touch_detection_process
        from unicorn import UC_HOOK_CODE,arm64_const as arm
        runtimes=[StockRuntime(os.environ['DUO2_STOCK_LIBRARY']) for _ in range(2)];traces=[[],[]]
        error=[0];mode=[0]
        for r,trace in zip(runtimes,traces):
            obj,frame=[r.alloc(n) for n in (0x19650,0xb900)];r.write(r.symbol('g_EosTraceLoggingSeverity'),'<i',0)
            def callback(uc,address,size,unused,r=r,trace=trace):
                argc=3 if address==0xc2a5e0 else 1 if address in (0xc2a5b0,0xc2a5d0) else 2
                args=tuple(uc.reg_read(getattr(arm,'UC_ARM64_REG_X'+str(i))) for i in range(argc));trace.append((address,args))
                if address!=0xc2a5e0:
                    r.write(frame+0xaf84,'<B',mode[0]%3);r.write(frame+0xaf86,'<B',(mode[0]//3)%3)
                    r.write(obj+0xca56,'<B',(mode[0]//9)%2)
                uc.reg_write(arm.UC_ARM64_REG_X0,(0xffffffff if address==error[0] else 0x100000000))
                uc.reg_write(arm.UC_ARM64_REG_PC,uc.reg_read(arm.UC_ARM64_REG_LR))
            for address in range(0xc2a580,0xc2a600,16):r.uc.hook_add(UC_HOOK_CODE,callback,begin=address,end=address)
        stats=install_reference_touch_detection_process(runtimes[1]);rng=random.Random(2026110891);a=runtimes[0]
        for case in range(4000):
            mode[0]=case%18;error[0]=rng.choice([0,*range(0xc2a580,0xc2a5e0,16)])
            before=rng.randbytes(a.heap-obj);returns=[]
            for r,trace in zip(runtimes,traces):trace.clear();r.uc.mem_write(obj,before);returns.append(r.call(0x5d982c,obj,frame))
            self.assertEqual(returns,[0,0],case);self.assertEqual(traces[0],traces[1],case)
            self.assertEqual(bytes(a.uc.mem_read(obj,a.heap-obj)),bytes(runtimes[1].uc.mem_read(obj,a.heap-obj)),case)
        self.assertEqual(len(stats['stages']),6)
        for key,value in stats.items():
            if key!='stages':self.assertGreater(value,0,key)

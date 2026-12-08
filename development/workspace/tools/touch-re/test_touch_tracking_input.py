import os
import random
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'),'private oracle not supplied')
class TrackingInputTests(unittest.TestCase):
    def test_whole_input_setup(self):
        from stock_runtime import StockRuntime
        from reference_touch_tracking_input_hook import install_reference_touch_tracking_input
        from unicorn import UC_HOOK_CODE,arm64_const as arm
        runtimes=[StockRuntime(os.environ['DUO2_STOCK_LIBRARY']) for _ in range(2)];traces=[[],[]];mode=[0]
        for r,trace in zip(runtimes,traces):
            obj,inputs,outputs,general,prepare,matching=[r.alloc(n) for n in (0x3000,32,32,1024,32,48)]
            r.write(r.symbol('_ZGVZN25TouchProcessingSharedData8InstanceEvE8instance'),'<B',1)
            def callback(uc,address,size,unused,r=r,trace=trace):
                trace.append(address)
                uc.reg_write(arm.UC_ARM64_REG_X0,mode[0]%4 if address==0xc29da0 else mode[0]*31)
                if address==0xc2a000:r.write(inputs+16,'<B',mode[0]%3)
                uc.reg_write(arm.UC_ARM64_REG_PC,uc.reg_read(arm.UC_ARM64_REG_LR))
            for address in (0xc29da0,0xc2a000):r.uc.hook_add(UC_HOOK_CODE,callback,begin=address,end=address)
        stats=install_reference_touch_tracking_input(runtimes[1]);rng=random.Random(2026110896);a=runtimes[0]
        for case in range(5000):
            mode[0]=case;before=rng.randbytes(a.heap-obj)
            for r,trace in zip(runtimes,traces):
                trace.clear();r.uc.mem_write(obj,before);r.write(inputs,'<Q',general);r.write(obj+0x2ea8,'<B',case%256)
                r.uc.reg_write(arm.UC_ARM64_REG_X25,0x12345678)
                r.call(0x5c15fc,obj,outputs,inputs,prepare,matching)
                self.assertEqual(r.uc.reg_read(arm.UC_ARM64_REG_X25),0x12345678,case)
            self.assertEqual(traces[0],traces[1],case)
            self.assertEqual(bytes(a.uc.mem_read(obj,a.heap-obj)),bytes(runtimes[1].uc.mem_read(obj,a.heap-obj)),case)
        for key,value in stats.items():self.assertGreater(value,0,key)

import os
import random
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'),'private oracle not supplied')
class TrackingInitTests(unittest.TestCase):
    def test_whole_tracking_init(self):
        from stock_runtime import StockRuntime
        from reference_touch_tracking_init_hook import install_reference_touch_tracking_init
        from unicorn import UC_HOOK_CODE,arm64_const as arm
        runtimes=[StockRuntime(os.environ['DUO2_STOCK_LIBRARY']) for _ in range(2)];traces=[[],[]];mode=[0]
        for r,trace in zip(runtimes,traces):
            project,frame,inputs,outputs=[r.alloc(n) for n in (0x33d0,0xb900,32,32)]
            def callback(uc,address,size,unused,r=r,trace=trace):
                argc={0xc29d90:2,0xc29da0:1,0xc29db0:3,0xc29dc0:3}[address]
                args=tuple(uc.reg_read(getattr(arm,'UC_ARM64_REG_X'+str(i))) for i in range(argc))
                trace.append((address,args))
                if address==0xc29d90:r.write(project+0x482,'<B',mode[0]%256)
                elif address==0xc29da0:uc.reg_write(arm.UC_ARM64_REG_X0,mode[0]%3)
                elif address==0xc29db0:r.write(inputs+16,'<B',mode[0]%256)
                uc.reg_write(arm.UC_ARM64_REG_PC,uc.reg_read(arm.UC_ARM64_REG_LR))
            for address in range(0xc29d90,0xc29dd0,16):r.uc.hook_add(UC_HOOK_CODE,callback,begin=address,end=address)
        stats=install_reference_touch_tracking_init(runtimes[1]);rng=random.Random(2026110894);a=runtimes[0]
        for case in range(5000):
            mode[0]=case;before=rng.randbytes(a.heap-project);shared_before=rng.randbytes(64)
            sequence=rng.choice([0,1,10,65534,65535]);previous=rng.choice([0,1,10,65534,65535])
            for r,trace in zip(runtimes,traces):
                trace.clear();r.uc.mem_write(project,before)
                shared=r.symbol('_ZZN25TouchProcessingSharedData8InstanceEvE8instance');r.uc.mem_write(shared,shared_before)
                r.write(shared+0x28,'<H',previous);r.write(r.symbol('_ZGVZN25TouchProcessingSharedData8InstanceEvE8instance'),'<B',1)
                r.write(project+0x480,'<H',case%16);r.write(frame+0xb6a8,'<H',sequence)
                r.call(0x5bde50,project,frame,inputs,outputs)
            self.assertEqual(traces[0],traces[1],case)
            self.assertEqual(bytes(a.uc.mem_read(project,a.heap-project)),bytes(runtimes[1].uc.mem_read(project,a.heap-project)),case)
        self.assertTrue(all(stats['buffers']));self.assertGreater(stats['recent'],0)

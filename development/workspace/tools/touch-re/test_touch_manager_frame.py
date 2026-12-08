import os
import random
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'),'private oracle not supplied')
class ManagerFrameTests(unittest.TestCase):
    def test_whole_frame(self):
        from stock_runtime import StockRuntime
        from reference_touch_manager_frame_hook import install_reference_touch_manager_frame
        from unicorn import UC_HOOK_CODE,arm64_const as arm
        runtimes=[StockRuntime(os.environ['DUO2_STOCK_LIBRARY']) for _ in range(2)];traces=[[],[]];mode=[0]
        for r,trace in zip(runtimes,traces):
            obj,frame,feedback,output,campo,projects=[r.alloc(n) for n in (0x19770,0xb900,32,128,128,32)]
            r.write(r.symbol('g_EosTraceLoggingSeverity'),'<i',0)
            r.write(r.symbol('_ZGVZN25TouchProcessingSharedData8InstanceEvE8instance'),'<B',1)
            r.write(r.symbol('_ZN17ProjectTuningMngr25mppProjectTuningMngrArrayE'),'<Q',projects)
            def callback(uc,address,size,unused,r=r,trace=trace):
                argc={0xc2a460:2,0xc2a470:2,0xc2a480:5,0xc2a490:1,0xc2a4a0:2}[address]
                trace.append((address,tuple(uc.reg_read(getattr(arm,'UC_ARM64_REG_X'+str(i))) for i in range(argc))))
                if address==0xc2a460:
                    r.write(frame+0xb75c,'<2B',mode[0]%3,(mode[0]//3)%3)
                    r.write(obj+0x19768,'<I',mode[0]%4)
                elif address==0xc2a480:
                    r.write(frame+0xb7cc,'<I',mode[0]);uc.reg_write(arm.UC_ARM64_REG_X0,0x100000000 if mode[0]%3 else 0xffffffff)
                elif address==0xc2a490:uc.reg_write(arm.UC_ARM64_REG_X0,mode[0]%4)
                uc.reg_write(arm.UC_ARM64_REG_PC,uc.reg_read(arm.UC_ARM64_REG_LR))
            for address in range(0xc2a460,0xc2a4b0,16):r.uc.hook_add(UC_HOOK_CODE,callback,begin=address,end=address)
        stats=install_reference_touch_manager_frame(runtimes[1]);rng=random.Random(2026110892);a=runtimes[0]
        for case in range(4000):
            mode[0]=case%36;before=rng.randbytes(a.heap-obj);returns=[]
            for r,trace in zip(runtimes,traces):
                trace.clear();r.uc.mem_write(obj,before);r.write(projects,'<4Q',obj,obj+16,obj+32,obj+48)
                returns.append(r.call(0x5d07bc,obj,feedback,frame,output,campo))
            self.assertEqual(returns[0],returns[1],case);self.assertEqual(traces[0],traces[1],case)
            self.assertEqual(bytes(a.uc.mem_read(obj,a.heap-obj)),bytes(runtimes[1].uc.mem_read(obj,a.heap-obj)),case)
        for key,value in stats.items():self.assertGreater(value,0,key)

import os
import random
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'),'private oracle not supplied')
class TrackingProcessTests(unittest.TestCase):
    def test_whole_tracking_process(self):
        from stock_runtime import StockRuntime
        from reference_touch_tracking_process_hook import install_reference_touch_tracking_process
        from unicorn import UC_HOOK_CODE,arm64_const as arm
        runtimes=[StockRuntime(os.environ['DUO2_STOCK_LIBRARY']) for _ in range(2)];traces=[[],[]];mode=[0]
        for r,trace in zip(runtimes,traces):
            obj,inputs,outputs,general,second=[r.alloc(n) for n in (0x3000,32,32,256,256)]
            r.write(r.symbol('_ZGVZN25TouchProcessingSharedData8InstanceEvE8instance'),'<B',1)
            def callback(uc,address,size,unused,r=r,trace=trace):
                argc={0xc29fb0:5,0xc29fc0:4,0xc28e60:2,0xc29fd0:2,0xc29fe0:2,0xc29ff0:3}[address]
                args=tuple(uc.reg_read(getattr(arm,'UC_ARM64_REG_X'+str(i))) for i in range(argc))
                payload=bytes(uc.mem_read(args[3],80)) if address==0xc29fb0 else bytes(uc.mem_read(args[1],32)) if address in (0xc29fc0,0xc29fd0,0xc29fe0) else bytes(uc.mem_read(args[1],48)) if address==0xc29ff0 else None
                trace.append((address,args,payload,uc.reg_read(arm.UC_ARM64_REG_S0) if address==0xc29fe0 else None))
                if address==0xc29fb0:
                    uc.mem_write(args[3],bytes([mode[0]%256])*80)
                    r.write(inputs+16,'<B',mode[0]%3)
                elif address==0xc29fc0:
                    r.write(inputs,'<Q',second);r.write(second+0xb9,'<B',mode[0]%2);r.write(inputs+17,'<B',(mode[0]//2)%2)
                elif address==0xc28e60:uc.reg_write(arm.UC_ARM64_REG_X0,mode[0]*111)
                elif address==0xc29fd0:r.write(r.read(inputs,'<Q')[0]+16,'<I',0xffffffff)
                uc.reg_write(arm.UC_ARM64_REG_PC,uc.reg_read(arm.UC_ARM64_REG_LR))
            for address in (0xc29fb0,0xc29fc0,0xc28e60,0xc29fd0,0xc29fe0,0xc29ff0):r.uc.hook_add(UC_HOOK_CODE,callback,begin=address,end=address)
        stats=install_reference_touch_tracking_process(runtimes[1]);rng=random.Random(2026110895);a=runtimes[0]
        for case in range(5000):
            mode[0]=case;before=rng.randbytes(a.heap-obj)
            for r,trace in zip(runtimes,traces):
                trace.clear();r.uc.mem_write(obj,before);r.write(inputs,'<Q',general);r.write(general+12,'<B',0x33 if case%5==0 else 0)
                r.call(0x5c1480,obj,outputs,inputs)
            self.assertEqual(traces[0],traces[1],case)
            self.assertEqual(bytes(a.uc.mem_read(obj,a.heap-obj)),bytes(runtimes[1].uc.mem_read(obj,a.heap-obj)),case)
        for key,value in stats.items():self.assertGreater(value,0,key)

import os
import random
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'),'private oracle not supplied')
class DetectionMatchInputTests(unittest.TestCase):
    def test_whole_match_preparation_and_callback_order(self):
        from stock_runtime import StockRuntime
        from reference_touch_detection_match_input_hook import install_reference_touch_detection_match_input
        from unicorn import UC_HOOK_CODE, arm64_const as arm
        runtimes=[StockRuntime(os.environ['DUO2_STOCK_LIBRARY']) for _ in range(2)]
        traces=[[],[]]
        for r,trace in zip(runtimes,traces):
            obj=r.alloc(0x19650)
            r.write(r.symbol('_ZGVZN9Hungarian8InstanceEvE8instance'),'<B',1)
            def callback(uc,address,size,unused,r=r,trace=trace):
                args=tuple(uc.reg_read(getattr(arm,'UC_ARM64_REG_X'+str(i))) for i in range(4 if address==0xc2a810 else 2))
                data=bytes(uc.mem_read(args[1],0x68))
                maps=tuple(bytes(uc.mem_read(ptr,48)) for ptr in args[2:])
                trace.append((address,args,data,maps))
                r.write(obj+0x1962c,'<I',(r.read(obj+0x1962c,'<I')[0]+1)&0xffffffff)
                uc.reg_write(arm.UC_ARM64_REG_X0,0x1234)
                uc.reg_write(arm.UC_ARM64_REG_PC,uc.reg_read(arm.UC_ARM64_REG_LR))
            for address in (0xc29e60,0xc29ef0,0xc2a810):
                r.uc.hook_add(UC_HOOK_CODE,callback,begin=address,end=address)
        stats=install_reference_touch_detection_match_input(runtimes[1])
        rng=random.Random(2026110861)
        a=runtimes[0]
        results=set()
        for case in range(6000):
            a.uc.mem_write(obj,rng.randbytes(a.heap-obj))
            a.write(obj+0x165d0,'<2f',rng.choice([0.,.1,.5,1.,100.]),rng.choice([0.,.1,.5,1.,100.]))
            a.write(obj+0x19608,'<f',rng.uniform(0,65535))
            counts=[0,0]
            for i in range(48):
                blob=obj+0xca58+i*0xb0
                label,kind=rng.randrange(3),rng.randrange(8)
                a.write(blob+0x41,'<B',label)
                a.write(blob+0x40,'<B',kind)
                counts[0]+=int(bool(label) and kind&254!=4)
                a.write(blob+0x24,'<2f',rng.uniform(-1000,1000),rng.uniform(-1000,1000))
                track=obj+0xf3e0+i*0x25c
                status=rng.randrange(6)
                a.write(track+0x3c,'<I',status)
                counts[1]+=int(status in (1,2))
                a.write(track,'<2f',rng.uniform(-1000,1000),rng.uniform(-1000,1000))
                a.write(track+0x1c,'<2f',rng.uniform(-10,10),rng.uniform(-10,10))
            if case%10==0:
                # Deliberately inconsistent count must exhaust safely at a rejected slot 47.
                a.write(obj+0xca58+47*0xb0+0x41,'<B',0)
                a.write(obj+0xf3e0+47*0x25c+0x3c,'<I',0)
                counts=[48,48]
            else:
                counts=[rng.randrange(count+1) for count in counts]
            a.write(obj+0xf3de,'<B',counts[0])
            a.write(obj+0x16520,'<B',counts[1])
            before=bytes(a.uc.mem_read(obj,a.heap-obj))
            outcomes=[]
            for r,trace in zip(runtimes,traces):
                trace.clear()
                r.uc.mem_write(obj,before)
                r.call(0x5dde40,obj)
                outcomes.append(r.uc.reg_read(arm.UC_ARM64_REG_X0))
            self.assertEqual(outcomes[0],outcomes[1],case)
            self.assertEqual(traces[0],traces[1],case)
            self.assertEqual(bytes(a.uc.mem_read(obj,a.heap-obj)),bytes(runtimes[1].uc.mem_read(obj,a.heap-obj)),case)
            results.add(outcomes[0])
        self.assertEqual(results,{0,0xffffffff})
        for key,value in stats.items(): self.assertGreater(value,0,key)

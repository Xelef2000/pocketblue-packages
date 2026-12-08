import os
import random
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'),'private oracle not supplied')
class DetectionPenFlowTests(unittest.TestCase):
    def test_whole_pen_flow(self):
        from stock_runtime import StockRuntime
        from reference_touch_detection_pen_flow_hook import install_reference_touch_detection_pen_flow
        from unicorn import UC_HOOK_CODE,arm64_const as arm
        runtimes=[StockRuntime(os.environ['DUO2_STOCK_LIBRARY']) for _ in range(2)]
        traces=[[],[]];mode=[0];learned=[0]
        for r,trace in zip(runtimes,traces):
            obj,frame=[r.alloc(n) for n in (0x19650,0xb900)]
            def callback(uc,address,size,unused,r=r,trace=trace):
                args=tuple(uc.reg_read(getattr(arm,'UC_ARM64_REG_X'+str(i))) for i in range(3))
                trace.append((address,args));track=args[2]
                if address==0xc2a890:uc.reg_write(arm.UC_ARM64_REG_X0,learned[0]&0xffffffff)
                else:
                    ring=r.read(track+0x259,'<B')[0]
                    r.write(track+0x78+ring*0x30,'<I',1 if mode[0]%2 else 2)
                    r.write(track+0x259,'<B',(ring+1)%10)
                    r.write(track+0x2e,'<H',65535)
                uc.reg_write(arm.UC_ARM64_REG_PC,uc.reg_read(arm.UC_ARM64_REG_LR))
            for address in (0xc2a870,0xc2a880,0xc2a890):r.uc.hook_add(UC_HOOK_CODE,callback,begin=address,end=address)
        stats=install_reference_touch_detection_pen_flow(runtimes[1])
        rng=random.Random(2026110884);a=runtimes[0]
        for case in range(5000):
            a.uc.mem_write(obj,rng.randbytes(a.heap-obj));mode[0]=case
            learned[0]=rng.choice([-32768,-360,-90,-1,0,1,90,359,360,32767,65535])
            a.write(frame+0xb7d8,'<B',case%8!=0)
            a.write(frame+0xb7e4,'<2H',rng.choice([0,100,8999,9000,18000,35999,65534,65535]),rng.randrange(3))
            a.write(frame+0xb7dc,'<I',rng.choice([0,74,75,140,141,235,236,345,346,360,361,400,0xffffffff]))
            occupied=0
            for i in range(48):
                track=obj+0xf3e0+i*0x25c;status=rng.randrange(5) if i<12 else 0;occupied+=bool(status)
                a.write(track+0x3c,'<I',status);a.write(track+0x259,'<B',rng.randrange(10))
                a.write(track+0x2e,'<H',rng.choice([0,1,100,32767,32768,65535]))
                for j in range(10):a.write(track+0x78+j*0x30,'<I',rng.randrange(6))
            a.write(obj+0x16521,'<B',occupied)
            before=bytes(a.uc.mem_read(obj,a.heap-obj))
            for r,trace in zip(runtimes,traces):
                trace.clear();r.uc.mem_write(obj,before);r.call(0x5ded24,obj,frame)
            self.assertEqual(traces[0],traces[1],case)
            self.assertEqual(bytes(a.uc.mem_read(obj,a.heap-obj)),bytes(runtimes[1].uc.mem_read(obj,a.heap-obj)),case)
        for key,value in stats.items():self.assertGreater(value,0,key)

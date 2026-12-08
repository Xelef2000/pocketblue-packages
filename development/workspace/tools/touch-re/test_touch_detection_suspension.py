import os
import random
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'),'private oracle not supplied')
class DetectionSuspensionTests(unittest.TestCase):
    def test_whole_suspension_with_mutating_callbacks(self):
        from stock_runtime import StockRuntime
        from reference_touch_detection_suspension_hook import install_reference_touch_detection_suspension
        from unicorn import UC_HOOK_CODE,arm64_const as arm
        runtimes=[StockRuntime(os.environ['DUO2_STOCK_LIBRARY']) for _ in range(2)]
        traces=[[],[]]
        result,new_index,new_age=[0],[0],[0]
        for r,trace in zip(runtimes,traces):
            obj,cfg,alternate,frame=[r.alloc(n) for n in (0x19650,0xe70,0xe70,16)]
            def callback(uc,address,size,unused,r=r,trace=trace):
                args=tuple(uc.reg_read(getattr(arm,'UC_ARM64_REG_X'+str(i))) for i in range(2 if address==0xc2a8b0 else 3))
                trace.append((address,args))
                if address==0xc2a8b0:
                    r.write(args[1]+0x259,'<B',new_index[0]);r.write(args[1]+0x2c,'<H',new_age[0])
                    r.write(obj+0x16608,'<Q',alternate)
                    uc.reg_write(arm.UC_ARM64_REG_X0,result[0])
                else:r.write(args[1]+0x3c,'<I',args[2])
                uc.reg_write(arm.UC_ARM64_REG_PC,uc.reg_read(arm.UC_ARM64_REG_LR))
            for address in (0xc2a8b0,0xc2a6f0):r.uc.hook_add(UC_HOOK_CODE,callback,begin=address,end=address)
        stats=install_reference_touch_detection_suspension(runtimes[1])
        rng=random.Random(2026110870)
        a=runtimes[0]
        for case in range(4000):
            a.uc.mem_write(obj,rng.randbytes(a.heap-obj))
            a.write(obj+0x16608,'<Q',cfg);a.write(obj+0x16538,'<Q',frame)
            a.write(obj+0x16520,'<B',rng.randrange(8))
            a.write(obj+0x16580,'<B',rng.randrange(3))
            a.write(frame,'<2f',rng.randrange(20),rng.randrange(20));a.write(frame+8,'<B',rng.randrange(3))
            for ptr in (cfg,alternate):
                a.write(ptr+0xe58,'<hh',rng.randrange(-2,5),rng.randrange(-2,5))
                a.write(ptr+0xe5c,'<3B',rng.choice([0,10,100,255]),rng.randrange(4),rng.choice([5,10,20,255]))
                a.write(ptr+0xe60,'<BbB',rng.choice([0,2,5,10,255]),rng.randrange(-3,4),rng.choice([0,1,2,255]))
            for i in range(8):
                blob=obj+0xca58+i*0xb0
                a.write(blob+0x49,'<2B',rng.randrange(3),rng.randrange(3))
            for i in range(48):
                track=obj+0xf3e0+i*0x25c
                a.write(track+0x3c,'<I',0 if case%30==0 else rng.choice([0,1,1,1,2,3,4]))
                a.write(track+0x252,'<H',rng.choice([0,0,0,1]))
                a.write(track+0x256,'<2B',rng.choice([0,1,1,1,2]),rng.randrange(3))
                a.write(track+0x259,'<B',rng.randrange(10))
                a.write(track+0x30,'<H',rng.randrange(8))
                a.write(track+0x2c,'<H',rng.choice([0,1,2,5,9,10,11,12,20]))
                a.write(track+0x34,'<H',rng.choice([0,0,1,65535]))
                a.write(track,'<2f',rng.randrange(20),rng.randrange(20))
                for j in range(10):
                    a.write(track+0x78+j*0x30,'<I',rng.choice([0,2,4,1,5]))
                    a.write(track+0x68+j*0x30,'<3f',rng.uniform(-2,10),rng.uniform(-2,10),rng.uniform(-2,10))
            result[0]=rng.choice([0,0,1,2,3]);new_index[0]=rng.randrange(10);new_age[0]=rng.randrange(20)
            before=bytes(a.uc.mem_read(obj,a.heap-obj))
            for r,trace in zip(runtimes,traces):
                trace.clear();r.uc.mem_write(obj,before)
                r.call(0x5df2ec,obj)
            self.assertEqual(traces[0],traces[1],case)
            self.assertEqual(bytes(a.uc.mem_read(obj,a.heap-obj)),bytes(runtimes[1].uc.mem_read(obj,a.heap-obj)),case)
        self.assertEqual(set(stats['reasons']),{'streak','kind','age','flag','evidence','proximity','palm-check'})
        self.assertEqual(set(stats['actions']),{'direct','young','delayed','keep'})
        for key in ('visited','free','exhausted','status_calls'):self.assertGreater(stats[key],0,key)

import os
import random
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'),'private oracle not supplied')
class ArrayCloseTests(unittest.TestCase):
    def test_whole_array_closing(self):
        from stock_runtime import StockRuntime
        from reference_touch_array_close_hook import install_reference_touch_array_close
        from unicorn import UC_HOOK_CODE,arm64_const as arm
        runtimes=[StockRuntime(os.environ['DUO2_STOCK_LIBRARY']) for _ in range(2)];traces=[[],[]];mode=[0]
        for r,trace in zip(runtimes,traces):
            obj,frame,inputs,tracks,cfg,second,projects=[r.alloc(n) for n in (0x2800,48,32,12*0x1f0,128,128,32)]
            r.write(r.symbol('_ZN17ProjectTuningMngr25mppProjectTuningMngrArrayE'),'<Q',projects)
            def callback(uc,address,size,unused,r=r,trace=trace):
                argc={0xc28f00:1,0xc2a0a0:1,0xc2a0b0:3,0xc29f10:2}[address]
                args=tuple(uc.reg_read(getattr(arm,'UC_ARM64_REG_X'+str(i))) for i in range(argc));trace.append((address,args))
                if address==0xc28f00:
                    r.write(inputs+16,'<B',0);uc.reg_write(arm.UC_ARM64_REG_X0,0x12345678)
                elif address==0xc2a0a0:uc.reg_write(arm.UC_ARM64_REG_X0,mode[0]%13)
                else:
                    r.write(obj+16,'<B',mode[0]%256)
                    r.write(args[0]+0x190,'<Q',0 if mode[0]%5==0 else r.read(args[0]+0x190,'<Q')[0])
                    if address==0xc2a0b0:uc.reg_write(arm.UC_ARM64_REG_X0,mode[0]%3)
                    else:
                        r.write(args[0]+0xd4,'<I',3);r.write(args[0]+0x144,'<f',2.5);r.write(obj+0x26f8,'<Q',second)
                uc.reg_write(arm.UC_ARM64_REG_PC,uc.reg_read(arm.UC_ARM64_REG_LR))
            for address in (0xc28f00,0xc2a0a0,0xc2a0b0,0xc29f10):r.uc.hook_add(UC_HOOK_CODE,callback,begin=address,end=address)
        stats=install_reference_touch_array_close(runtimes[1]);rng=random.Random(20261108103);a=runtimes[0]
        for case in range(5000):
            mode[0]=case;a.uc.mem_write(obj,rng.randbytes(a.heap-obj));count=case%13
            a.write(obj,'<Q',tracks if count else 0);a.write(obj+0x270c,'<I',case%4)
            a.write(projects,'<4Q',obj,obj+16,obj+32,obj+48);a.write(obj+0x26f8,'<Q',cfg)
            a.write(obj+20,'<f',0.01);a.write(cfg+0x48,'<f',0.125);a.write(second+0x48,'<f',0.25);a.write(inputs+16,'<B',case%3)
            for i in range(count):
                track=tracks+i*0x1f0;a.write(track+0x190,'<Q',track+0x1f0 if i+1<count else 0)
                a.write(track+0xd4,'<I',rng.randrange(8));a.write(track+0x144,'<f',rng.uniform(0,10));a.write(track+0xf8,'<f',rng.uniform(0,10))
            before=bytes(a.uc.mem_read(obj,a.heap-obj))
            for r,trace in zip(runtimes,traces):trace.clear();r.uc.mem_write(obj,before);r.call(0x5c585c,obj,frame,inputs)
            self.assertEqual(traces[0],traces[1],case)
            self.assertEqual(bytes(a.uc.mem_read(obj,a.heap-obj)),bytes(runtimes[1].uc.mem_read(obj,a.heap-obj)),case)
        for key,value in stats.items():self.assertGreater(value,0,key)

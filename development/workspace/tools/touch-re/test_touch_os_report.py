import os
import random
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'),'private oracle not supplied')
class OsReportTests(unittest.TestCase):
    def test_whole_report_with_mutating_callbacks(self):
        from stock_runtime import StockRuntime
        from reference_touch_os_report_hook import install_reference_touch_os_report
        from unicorn import UC_HOOK_CODE,arm64_const as arm
        runtimes=[StockRuntime(os.environ['DUO2_STOCK_LIBRARY']) for _ in range(2)];traces=[[],[]];mode=[0]
        for r,trace in zip(runtimes,traces):
            obj,frame,output,tracks,cfg,second_cfg,reports,other,counters=[r.alloc(n) for n in (0x2800,48,16,12*0x1f0,128,128,6200,6200,32)]
            r.write(r.symbol('g_EosTraceLoggingSeverity'),'<i',0)
            def callback(uc,address,size,unused,r=r,trace=trace):
                argc=2 if address==0xc29f10 else 6
                args=tuple(uc.reg_read(getattr(arm,'UC_ARM64_REG_X'+str(i))) for i in range(argc))
                trace.append((address,args,bytes(uc.mem_read(args[1],24)) if argc==6 else None))
                if address==0xc29f10:
                    r.write(args[0]+0xd4,'<I',5);r.write(obj+16,'<B',mode[0]%256);r.write(obj+0x26e8,'<Q',second_cfg)
                else:
                    r.write(args[5],'<B',mode[0]%3);r.write(args[1]+20,'<B',(mode[0]//3)%3)
                    r.write(args[2]+8,'<2f',99.,100.)
                    r.write(output,'<Q',other if mode[0]%2 else reports)
                    if mode[0]%5==0:r.write(args[2]+0x190,'<Q',0)
                uc.reg_write(arm.UC_ARM64_REG_PC,uc.reg_read(arm.UC_ARM64_REG_LR))
            for address in (0xc29f10,0xc2a0c0):r.uc.hook_add(UC_HOOK_CODE,callback,begin=address,end=address)
        stats=install_reference_touch_os_report(runtimes[1]);rng=random.Random(20261108104);a=runtimes[0]
        for case in range(5000):
            mode[0]=case;a.uc.mem_write(obj,rng.randbytes(a.heap-obj));count=case%13
            a.write(obj,'<Q',tracks if count else 0);a.write(obj+0x26e8,'<Q',cfg);a.write(obj+0x271a,'<B',rng.choice([0,1,3,10,255]))
            a.write(frame+8,'<Q',output);a.write(output,'<2Q',reports,counters)
            a.write(reports,'<B',0);a.write(other,'<B',rng.choice([0,1,10,254,255]));a.write(frame+0x2c,'<H',rng.choice([0,1,5,10,50,100,65535]))
            for config in (cfg,second_cfg):a.write(config+0x38,'<4f',*(rng.uniform(-5,5) for _ in range(4)));a.write(config+0x74,'<B',rng.randrange(3))
            for i in range(count):
                track=tracks+i*0x1f0;a.write(track+0x190,'<Q',track+0x1f0 if i+1<count else 0)
                a.write(track+0xd4,'<I',rng.randrange(8));a.write(track+0x148,'<B',rng.randrange(3))
                a.write(track+0x154,'<3B',rng.randrange(2),0,rng.randrange(3))
                a.write(track+8,'<4f',*(rng.uniform(-100,100) for _ in range(4)));a.write(track+0x50,'<2f',rng.uniform(0,10),rng.uniform(0,10))
                a.write(track+0x1d0,'<I',rng.choice([0,1,5,10,50,100,65535,0xffffffff]))
            before=bytes(a.uc.mem_read(obj,a.heap-obj))
            for r,trace in zip(runtimes,traces):trace.clear();r.uc.mem_write(obj,before);r.call(0x5c5a0c,obj,frame)
            self.assertEqual(traces[0],traces[1],case)
            self.assertEqual(bytes(a.uc.mem_read(obj,a.heap-obj)),bytes(runtimes[1].uc.mem_read(obj,a.heap-obj)),case)
        for key,value in stats.items():self.assertGreater(value,0,key)

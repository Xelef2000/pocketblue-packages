import os
import random
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
class DetectionReliefTests(unittest.TestCase):
    def test_whole_helpers(self):
        from stock_runtime import StockRuntime
        from reference_touch_detection_relief_hook import install_reference_touch_detection_relief
        runtimes = [StockRuntime(os.environ['DUO2_STOCK_LIBRARY']) for _ in range(2)]
        for r in runtimes:
            obj, external, blob, cfg = [r.alloc(n) for n in (0x19650,0x270,0xc0,0xe00)]
        stats = install_reference_touch_detection_relief(runtimes[1])
        rng = random.Random(2026110849)
        a = runtimes[0]
        for case in range(3000):
            a.uc.mem_write(obj,rng.randbytes(a.heap-obj))
            a.write(obj+0x16608,'<Q',cfg)
            a.write(obj+0x16521,'<B',rng.randrange(49))
            for ptr in [external]+[obj+0xf3e0+i*0x25c for i in range(48)]:
                a.write(ptr+0x3c,'<I',0 if ptr==obj+0xf3e0+47*0x25c else rng.randrange(6))
                a.write(ptr+0x259,'<B',rng.randrange(10))
                a.write(ptr+0x2c,'<H',rng.choice([0,1,2,3,10,255,65535]))
                a.write(ptr+0x1c,'<2f',rng.uniform(-100,100),rng.uniform(-100,100))
                for i in range(10):
                    a.write(ptr+0x78+i*0x30,'<I',rng.randrange(6))
                    a.write(ptr+0x80+i*0x30,'<4f',rng.choice([-1.,0.,1.,10.]),rng.choice([-1.,0.,1.,10.]),rng.choice([2.,10.,20.]),rng.choice([2.,10.,20.]))
                    a.write(ptr+0x68+i*0x30,'<4f',*[rng.uniform(-100,100) for _ in range(4)])
            for kind in range(6):
                a.write(cfg+0xd84+kind*16,'<4h',*[rng.choice([-32768,-10,0,10,32767]) for _ in range(4)])
                a.write(cfg+0xd8c+kind*16,'<4B',rng.randrange(3),rng.choice([0,1,2,10,255]),rng.choice([0,1,2,10,255]),rng.randrange(256))
            a.write(blob+0x30,'<4H',rng.choice([0,1,2,10]),rng.choice([0,1,2,10]),rng.choice([2,10,20]),rng.choice([2,10,20]))
            track = rng.choice([external,obj+0xf3e0+rng.randrange(48)*0x25c])
            for address in (0x5e6240,0x5e61bc):
                before=bytes(a.uc.mem_read(obj,a.heap-obj))
                for r in runtimes:
                    r.uc.mem_write(obj,before)
                    r.call(address,obj,track,blob)
                self.assertEqual(bytes(a.uc.mem_read(obj,a.heap-obj)),bytes(runtimes[1].uc.mem_read(obj,a.heap-obj)),(case,hex(address)))
        for key,count in stats.items():
            if key.startswith("inline_"):
                continue
            self.assertGreater(count,0,key)

    def test_inline_rectangles_and_live_pointers(self):
        from stock_runtime import StockRuntime
        from reference_touch_detection_relief_hook import install_reference_touch_detection_relief
        from unicorn import UC_HOOK_CODE, arm64_const as arm
        runtimes=[StockRuntime(os.environ['DUO2_STOCK_LIBRARY']) for _ in range(2)]
        for r in runtimes:
            obj,blob,cfg=[r.alloc(n) for n in (0x19650,0xc0,0xe00)]
            def stop(uc,address,size,unused):
                uc.emu_stop()
            for pc in (0x5de450,0x5de358,0x5deb38):
                r.uc.hook_add(UC_HOOK_CODE,stop,begin=pc,end=pc)
        stats=install_reference_touch_detection_relief(runtimes[1])
        rng=random.Random(2026110850)
        a=runtimes[0]
        for case in range(4000):
            a.uc.mem_write(obj,rng.randbytes(a.heap-obj))
            slot,index,kind=rng.randrange(48),rng.randrange(10),rng.randrange(6)
            trackbase=obj+slot*0x25c
            track=trackbase+0xf3e0
            a.write(obj+0x16608,'<Q',cfg)
            a.write(track+0x259,'<B',index)
            a.write(track+0x78+index*0x30,'<I',kind)
            a.write(track+0x1c,'<2f',rng.uniform(-1000,1000),rng.uniform(-1000,1000))
            a.write(blob+0x30,'<4H',*[rng.randrange(65536) for _ in range(4)])
            a.write(cfg+0xd8f+kind*16,'<B',rng.randrange(256))
            status=rng.randrange(6)
            before=bytes(a.uc.mem_read(obj,a.heap-obj))
            for start,stop_pc in ((0x5de3b8,0x5de450 if status==1 else 0x5de358),(0x5dea9c,0x5deb38)):
                live=[]
                for r in runtimes:
                    r.uc.mem_write(obj,before)
                    regs={1:0x25c,2:0xb0,4:0x30,5:0xf458,8:trackbase,9:status,10:trackbase,11:cfg+kind*16,
                          12:trackbase+index*0x30,13:blob-0xca58,14:blob+0x30,16:track+0x259,
                          19:obj,21:slot,22:index,23:kind,26:obj+0x16520,28:track+0x1c}
                    if start==0x5dea9c:
                        regs.update({7:blob+0x30,14:track+0x259,25:blob+0x34,30:blob+0x36})
                        for off,ptr in ((0x20,track+0x1c),(0x18,track+0x20),(0x30,blob+0x32)):
                            r.write(0x50ff000+off,'<Q',ptr)
                    for i,v in regs.items():
                        r.uc.reg_write(getattr(arm,'UC_ARM64_REG_X'+str(i)),v)
                    # call() sets LR; initial block creates LR's live data pointer.
                    if start==0x5dea9c:
                        # Preserve native live X30 while setting only SP/stop explicitly.
                        r.uc.reg_write(arm.UC_ARM64_REG_SP,0x50ff000)
                        r.uc.emu_start(start,stop_pc,count=1000)
                        self.assertEqual(r.uc.reg_read(arm.UC_ARM64_REG_PC),stop_pc)
                    else:
                        r.call(start,stop_at=stop_pc)
                        live.append(tuple(r.uc.reg_read(getattr(arm,'UC_ARM64_REG_X'+str(i))) for i in (7,11,25,30)))
                self.assertEqual(bytes(a.uc.mem_read(obj,a.heap-obj)),bytes(runtimes[1].uc.mem_read(obj,a.heap-obj)),(case,hex(start)))
                if live:
                    self.assertEqual(live[0],live[1],case)
        self.assertEqual(stats['inline_initial'],4000)
        self.assertEqual(stats['inline_refresh'],4000)

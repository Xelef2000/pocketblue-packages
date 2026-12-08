import os
import random
import struct
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'),'private oracle not supplied')
class DetectionFillTests(unittest.TestCase):
    def test_policy_blocks(self):
        from stock_runtime import StockRuntime
        from reference_touch_detection_fill_hook import install_reference_touch_detection_fill
        from unicorn import UC_HOOK_CODE, arm64_const as arm
        stages={0x5df9f4:((0x5dfc8c,0x5dfa04,0x5dfe04),(19,20,21,22,23,24,25,26,27,28)),
                0x5dfb1c:((0x5dfb4c,0x5dfbec),(8,9,19,20,21,22,23,24,25,26,27,28)),
                0x5dfe04:((0x5dfe34,0x5e0030),(19,20,21,22,23,24,25,26,27,28)),
                0x5dfbec:((0x5dfc44,0x5e003c,0x5dfc70),(9,15,19,20,21,22,23,24,25,26,27,28)),
                0x5dfc70:((0x5dfed4,),(19,20,21,22,23,24,26,27,28)),
                0x5dfed4:((0x5dff04,0x5dff48),(19,20,21,22,23,24,25,26,27,28)),
                0x5dfd3c:((0x5dfde8,0x5dfe90),(19,20,21,22,23,24,25,26,27,28))}
        rng=random.Random(2026110857)
        for start,(stops,live) in stages.items():
            runtimes=[StockRuntime(os.environ['DUO2_STOCK_LIBRARY']) for _ in range(2)]
            for r in runtimes:
                obj,cfg,heat,reports=[r.alloc(n) for n in (0x19650,0xe80,288*156,256*0x34)]
                def stop(uc,address,size,unused): uc.emu_stop()
                for pc in stops: r.uc.hook_add(UC_HOOK_CODE,stop,begin=pc,end=pc)
            install_reference_touch_detection_fill(runtimes[1],only=(start,))
            a=runtimes[0]
            observed=set()
            for case in range(3000):
                a.uc.mem_write(obj,rng.randbytes(a.heap-obj))
                slot,index=rng.randrange(48),rng.randrange(10)
                track=obj+0xf3e0+slot*0x25c
                a.write(obj+0x16608,'<Q',cfg)
                a.write(obj+0x16524,'<2H',156,288)
                a.write(track+0x46,'<B',rng.randrange(3))
                a.write(track+0x2c,'<H',rng.randrange(10))
                a.write(obj+0x19632,'<H',rng.randrange(10))
                a.write(track+0x34,'<H',rng.choice([0,1,2,3,4,65535]))
                a.write(track+0x41,'<B',rng.randrange(256))
                a.write(cfg+0xe5f,'<B',rng.randrange(256))
                a.write(cfg+12,'<f',rng.choice([0.,.1,.3,.5,1.]))
                for off in (8,16,20):
                    a.write(track+0x60+index*0x30+off,'<f',rng.choice([-201.,-200.,-199.,float('nan'),float('inf'),-float('inf')]))
                pos=tuple(rng.choice([-1.,0.,1.,20.,155.,156.,287.,288.,300.]) for _ in range(2))
                before=bytes(a.uc.mem_read(obj,a.heap-obj))
                outcomes=[]
                kind,delay=rng.randrange(8),rng.randrange(256)
                for r in runtimes:
                    r.uc.mem_write(obj,before)
                    r.write(0x50ff020,'<Q',obj+0x19632)
                    r.write(0x50ff060,'<2f',*pos)
                    regs={8:struct.unpack("<Q",struct.pack("<2f",*pos))[0] if start==0x5dfd3c else delay if start==0x5dfed4 else index,9:kind,14:0x30,15:0x120 if start==0x5dfd3c else 0xf414,19:2,20:obj,21:heat,22:slot,23:reports,24:track,25:track+0x41,26:0x25c,27:obj+0x16521,28:12}
                    for i,v in regs.items(): r.uc.reg_write(getattr(arm,'UC_ARM64_REG_X'+str(i)),v)
                    r.uc.reg_write(arm.UC_ARM64_REG_S8,0x3f000000)
                    r.uc.reg_write(arm.UC_ARM64_REG_S9,0x3f800000)
                    r.uc.reg_write(arm.UC_ARM64_REG_SP,0x50ff000)
                    r.uc.reg_write(arm.UC_ARM64_REG_LR,r.stop)
                    r.uc.emu_start(start,r.stop,count=10000)
                    pc=r.uc.reg_read(arm.UC_ARM64_REG_PC)
                    self.assertIn(pc,stops)
                    outcomes.append((pc,tuple(r.uc.reg_read(getattr(arm,'UC_ARM64_REG_X'+str(i))) for i in live)))
                self.assertEqual(outcomes[0],outcomes[1],(case,hex(start),pos,a.read(cfg+12,'<f'),[(i,a.uc.reg_read(getattr(arm,'UC_ARM64_REG_X'+str(i)))) for i in (8,9,10,11,12,13,14)]))
                observed.add(outcomes[0][0])
                self.assertEqual(bytes(a.uc.mem_read(obj,a.heap-obj)),bytes(runtimes[1].uc.mem_read(obj,a.heap-obj)),(case,hex(start)))
                self.assertEqual(bytes(a.uc.mem_read(0x50ff060,8)),bytes(runtimes[1].uc.mem_read(0x50ff060,8)),(case,hex(start)))
                if start==0x5dfed4 and outcomes[0][0]==0x5dff48:
                    self.assertEqual(a.uc.reg_read(arm.UC_ARM64_REG_W8)&255,runtimes[1].uc.reg_read(arm.UC_ARM64_REG_W8)&255)
                if start==0x5dfc70:
                    self.assertEqual(a.uc.reg_read(arm.UC_ARM64_REG_W8)&255,runtimes[1].uc.reg_read(arm.UC_ARM64_REG_W8)&255)
            self.assertEqual(observed,set(stops),hex(start))

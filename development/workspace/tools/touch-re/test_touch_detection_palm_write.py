import os
import random
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'),'private oracle not supplied')
class DetectionPalmWriteTests(unittest.TestCase):
    def test_leaf_and_inline(self):
        from stock_runtime import StockRuntime
        from reference_touch_detection_palm_write_hook import install_reference_touch_detection_palm_write
        from unicorn import UC_HOOK_CODE, arm64_const as arm
        runtimes=[StockRuntime(os.environ['DUO2_STOCK_LIBRARY']) for _ in range(2)]
        for r in runtimes:
            obj=r.alloc(0x19650)
            def stop(uc,address,size,unused):
                uc.emu_stop()
            r.uc.hook_add(UC_HOOK_CODE,stop,begin=0x5de358,end=0x5de358)
        stats=install_reference_touch_detection_palm_write(runtimes[1])
        rng=random.Random(2026110851)
        a=runtimes[0]
        for case in range(2000):
            a.uc.mem_write(obj,rng.randbytes(a.heap-obj))
            a.uc.mem_write(obj+0xf0fa,bytes(rng.randrange(4) for _ in range(256)))
            slot,blob_index=rng.randrange(48),rng.randrange(8)
            blob=obj+0xca58+blob_index*0xb0
            a.write(blob+0x30,'<4H',rng.randrange(16),rng.randrange(10),rng.randrange(32),rng.randrange(20))
            a.write(blob+0x41,'<B',rng.randrange(4))
            a.write(obj+0x16530,'<B',rng.randrange(3))
            a.write(obj+0x1652c,'<H',rng.choice([0,1,9,10,11,255,256,65535]))
            a.write(obj+0x1652e,'<B',rng.choice([0,1,2,3,31,32,33,255]))
            a.write(obj+0xf3e0+slot*0x25c+0x25a,'<B',rng.choice([0,1,2,255]))
            before=bytes(a.uc.mem_read(obj,a.heap-obj))
            flag=rng.randrange(4)
            for start in (0x5e7030,0x5deba8):
                for r in runtimes:
                    r.uc.mem_write(obj,before)
                    if start==0x5e7030:
                        r.call(start,obj,blob,flag)
                    else:
                        r.write(0x50ff030,'<Q',blob+0x32)
                        r.write(0x50ff100-0x28,'<Q',blob_index)
                        regs={1:0x25c,2:0xb0,3:2,7:blob+0x30,17:3,19:obj,20:0xba78,21:slot,24:0xf0fa,
                              25:blob+0x34,26:obj+0x16520,27:72,28:0xaf80,29:0x50ff100,30:blob+0x36}
                        for i,v in regs.items():
                            r.uc.reg_write(getattr(arm,'UC_ARM64_REG_X'+str(i)),v)
                        r.uc.reg_write(arm.UC_ARM64_REG_SP,0x50ff000)
                        r.uc.emu_start(start,0x5de358,count=100000)
                        self.assertEqual(r.uc.reg_read(arm.UC_ARM64_REG_PC),0x5de358)
                        for i in (3,17,21,26):
                            self.assertEqual(r.uc.reg_read(getattr(arm,'UC_ARM64_REG_X'+str(i))),regs[i])
                self.assertEqual(bytes(a.uc.mem_read(obj,a.heap-obj)),bytes(runtimes[1].uc.mem_read(obj,a.heap-obj)),(case,hex(start)))
        for key,count in stats.items():
            self.assertGreater(count,0,key)

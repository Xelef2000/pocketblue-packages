import os
import random
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
class TrackReportStateOracleTests(unittest.TestCase):
    def test_drop_and_trailing_blocks(self):
        from stock_runtime import StockRuntime
        from reference_touch_track_report_state_hook import install_reference_touch_track_report_state
        from reference_touch_velocity_hook import put_float
        from unicorn import UC_HOOK_CODE, arm64_const as arm
        rs = [StockRuntime(os.environ['DUO2_STOCK_LIBRARY']) for _ in range(2)]
        for r in rs:
            obj,frame,report,cfg,matching,region,jitter = [r.alloc(n) for n in (0x210,64,64,0xe90,128,16,160)]
            for end in (0x5c77ac,0x5c7d90,0x5c7d9c,0x5c7dc0,0x5c7ddc):
                r.uc.hook_add(UC_HOOK_CODE,lambda uc,*args:uc.emu_stop(),begin=end,end=end)
        stats = install_reference_touch_track_report_state(rs[1])
        rng = random.Random(2026110836)
        for case in range(5000):
            a = rs[0]
            a.uc.mem_write(obj,rng.randbytes(a.heap-obj))
            a.write(obj+0x1a8,'<Q',cfg)
            a.write(obj+0x1b8,'<Q',region)
            a.write(region,'<5B',rng.choice([0,1,1,2]),10,30,20,40)
            a.write(obj+0x40,'<2f',rng.choice([0,10,20,30,50]),rng.choice([0,20,30,40,50]))
            a.write(obj+0x150,'<I',rng.choice([0,1,2,3,4,255,65535,0xffffffff]))
            a.write(obj+0x100,'<f',rng.uniform(0,1000))
            a.write(obj+0xd4,'<I',rng.randrange(5))
            a.write(obj+0x10d,'<B',rng.randrange(4))
            a.write(obj+0x14c,'<I',rng.randrange(3))
            a.write(obj+0x154,'<3B',rng.randrange(3),rng.randrange(3),rng.randrange(3))
            a.write(frame,'<4B',rng.randrange(3),0,rng.randrange(3),rng.randrange(3))
            a.write(frame+0x2b,'<B',rng.randrange(3))
            a.write(cfg+0xe7c,'<2H',rng.randrange(5),rng.randrange(5))
            a.write(matching+0x5a,'<B',rng.randrange(5))
            a.write(report+0x26,'<B',rng.choice([0,1,8]))
            a.write(jitter+0x9d,'<B',rng.randrange(3))
            noise = rng.randrange(3)
            before = bytes(a.uc.mem_read(obj,a.heap-obj))
            blocks = [(0x5c97bc,None),(0x5c7778,0x5c77ac),(0x5c7da8,0x5c7dc0),(0x5c7dd0,0x5c7ddc)]
            active = a.read(jitter+0x9d,'<B')[0] == 1 and a.read(obj+0xd4,'<I')[0] != 1
            blocks.append((0x5c7d64,0x5c7d90 if active else 0x5c7d9c))
            for entry,end in blocks:
                for r in rs:
                    r.uc.mem_write(obj,before)
                    r.write(0xd2e3d0,'<Q',matching)
                    r.write(0xd2e3d8,'<Q',jitter)
                    r.write(0xd2e3c0,'<B',noise)
                    r.write(r.symbol('_ZGVZN25TouchProcessingSharedData8InstanceEvE8instance'),'<B',1)
                    r.uc.reg_write(arm.UC_ARM64_REG_X19,obj)
                    r.uc.reg_write(arm.UC_ARM64_REG_X20,report)
                    r.uc.reg_write(arm.UC_ARM64_REG_D0,0x8000000000000000)
                    put_float(r.uc,arm.UC_ARM64_REG_S10,1.)
                    r.call(entry,obj,frame,report,stop_at=end)
                self.assertEqual(bytes(rs[0].uc.mem_read(obj,a.heap-obj)),bytes(rs[1].uc.mem_read(obj,a.heap-obj)),(case,hex(entry)))
        self.assertEqual(set(stats['reasons']),{'accepted','noise-delay','source-delay','invalid','kind-delay','virtual-delay'})

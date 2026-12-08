import os
import random
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'),'private oracle not supplied')
class DetectionPostTracksTests(unittest.TestCase):
    def test_whole_track_postprocess_with_mutating_status(self):
        from stock_runtime import StockRuntime
        from reference_touch_detection_post_tracks_hook import install_reference_touch_detection_post_tracks
        from unicorn import UC_HOOK_CODE,arm64_const as arm
        runtimes=[StockRuntime(os.environ['DUO2_STOCK_LIBRARY']) for _ in range(2)]
        traces=[[],[]]
        state,count,ring=[0],[0],[0]
        for r,trace in zip(runtimes,traces):
            obj,cfg=[r.alloc(n) for n in (0x19650,0xe80)]
            def callback(uc,address,size,unused,r=r,trace=trace):
                args=tuple(uc.reg_read(getattr(arm,'UC_ARM64_REG_X'+str(i))) for i in range(3))
                trace.append(args)
                r.write(args[1]+0x3c,'<I',state[0]);r.write(args[1]+0x259,'<B',ring[0])
                r.write(obj+0x16521,'<B',count[0])
                uc.reg_write(arm.UC_ARM64_REG_PC,uc.reg_read(arm.UC_ARM64_REG_LR))
            r.uc.hook_add(UC_HOOK_CODE,callback,begin=0xc2a6f0,end=0xc2a6f0)
        stats=install_reference_touch_detection_post_tracks(runtimes[1])
        rng=random.Random(2026110871)
        a=runtimes[0]
        for case in range(5000):
            a.uc.mem_write(obj,rng.randbytes(a.heap-obj))
            a.write(obj+0x16608,'<Q',cfg)
            a.write(obj+0x16521,'<B',rng.randrange(10))
            a.write(obj+0x16582,'<B',rng.choice([0,1,10,49,50,51,55,56,255]))
            for i in range(48):
                track=obj+0xf3e0+i*0x25c
                a.write(track+0x3c,'<I',0 if case%20==0 else rng.randrange(6))
                a.write(track+0x259,'<B',rng.randrange(10))
                for j in range(10):a.write(track+0x78+j*0x30,'<I',rng.randrange(7))
            state[0]=rng.choice([0,1,4]);count[0]=rng.randrange(10);ring[0]=rng.randrange(10)
            before=bytes(a.uc.mem_read(obj,a.heap-obj))
            returned=[]
            for r,trace in zip(runtimes,traces):
                trace.clear();r.uc.mem_write(obj,before)
                r.call(0x5dab48,obj)
                returned.append(r.uc.reg_read(arm.UC_ARM64_REG_X0))
            self.assertEqual(returned[0],returned[1],case)
            self.assertEqual(traces[0],traces[1],case)
            self.assertEqual(bytes(a.uc.mem_read(obj,a.heap-obj)),bytes(runtimes[1].uc.mem_read(obj,a.heap-obj)),case)
        for key,value in stats.items():self.assertGreater(value,0,key)

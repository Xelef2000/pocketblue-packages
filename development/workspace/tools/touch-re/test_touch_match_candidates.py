import os
import random
import struct
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'),'private oracle not supplied')
class MatchCandidatesTests(unittest.TestCase):
    def test_dispatch_and_nearest(self):
        from stock_runtime import StockRuntime
        from reference_touch_match_candidates_hook import install_reference_touch_match_candidates
        from unicorn import UC_HOOK_CODE,arm64_const as arm
        runtimes=[StockRuntime(os.environ['DUO2_STOCK_LIBRARY']) for _ in range(2)];traces=[[],[]]
        for r,trace in zip(runtimes,traces):
            obj,frame,tracks,blobs=[r.alloc(n) for n in (0x3000,64,20*0x1f0,20*64)]
            def callback(uc,address,size,unused,r=r,trace=trace):
                def reg(i):return uc.reg_read(getattr(arm,'UC_ARM64_REG_X'+str(i)))
                if address==0xc29e80:
                    trace.append((address,reg(0),reg(1)));index=(reg(1)-tracks-0x20)//0x1f0
                    bits=struct.unpack('<I',struct.pack('<f',distances[index]))[0];uc.reg_write(arm.UC_ARM64_REG_S0,bits)
                    # Change eligibility of later tracks after distance calculation.
                    r.write(tracks+((index+1)%20)*0x1f0+0x108,'<B',case%2)
                elif address==0xc29ea0:
                    trace.append((address,reg(0)));uc.reg_write(arm.UC_ARM64_REG_X0,case%21)
                elif address==0xc29e70:
                    trace.append((address,reg(0),reg(1)));uc.reg_write(arm.UC_ARM64_REG_X0,blobs+reg(1)*64)
                else:
                    n=5 if address==0xc29e90 else 4 if address==0xc29eb0 else 3 if address==0xc2a370 else 2
                    trace.append((address,tuple(reg(i) for i in range(n)),uc.reg_read(arm.UC_ARM64_REG_S0) if address==0xc29e90 else None))
                uc.reg_write(arm.UC_ARM64_REG_PC,uc.reg_read(arm.UC_ARM64_REG_LR))
            for addr in (0xc29e80,0xc29ea0,0xc29e70,0xc29e90,0xc29eb0,0xc2a370,0xc2a360):r.uc.hook_add(UC_HOOK_CODE,callback,begin=addr,end=addr)
        stats=install_reference_touch_match_candidates(runtimes[1]);rng=random.Random(20261108111);a=runtimes[0]
        for case in range(6000):
            a.uc.mem_write(obj,rng.randbytes(a.heap-obj));count=case%21
            for i in range(20):
                p=tracks+i*0x1f0;a.write(p+0x190,'<Q',p+0x1f0 if i+1<count else 0);a.write(p+0xd4,'<I',rng.randrange(8));a.write(p+0x108,'<B',rng.randrange(2))
                p=blobs+i*64;a.write(p+0x26,'<B',rng.randrange(9));a.write(p+0x2d,'<2B',rng.randrange(3),rng.randrange(2))
            distances=[rng.choice([0.,1.,2.,3.,float('nan'),float('inf'),3.4028234663852886e38]) for _ in range(20)]
            for address,args,pointer in ((0x5cc9b4,(obj,frame),blobs),(0x5c6eb0,(obj,blobs,frame),tracks if count else 0)):
                a.write(obj,'<Q',pointer);before=bytes(a.uc.mem_read(obj,a.heap-obj))
                for r,trace in zip(runtimes,traces):trace.clear();r.uc.mem_write(obj,before);r.call(address,*args)
                self.assertEqual(traces[0],traces[1],(case,address))
                self.assertEqual(bytes(a.uc.mem_read(obj,a.heap-obj)),bytes(runtimes[1].uc.mem_read(obj,a.heap-obj)),(case,address))
        for key,value in stats.items():self.assertGreater(value,0,key)

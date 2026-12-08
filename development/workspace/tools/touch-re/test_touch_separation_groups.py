import os
import random
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'),'private oracle not supplied')
class SeparationGroupsTests(unittest.TestCase):
    def test_storage_and_index_lists(self):
        from stock_runtime import StockRuntime
        from reference_touch_separation_groups_hook import install_reference_touch_separation_groups
        from unicorn import UC_HOOK_CODE,arm64_const as arm
        runtimes=[StockRuntime(os.environ['DUO2_STOCK_LIBRARY']) for _ in range(2)]
        for r in runtimes:
            obj,report,out,tracks,blobs=[r.alloc(n) for n in (0x700,64,256,20*0x1f0,20*64)]
            def callback(uc,address,size,unused,r=r):
                value=case%21 if address==0xc29ea0 else blobs+uc.reg_read(arm.UC_ARM64_REG_X1)*64
                uc.reg_write(arm.UC_ARM64_REG_X0,value);uc.reg_write(arm.UC_ARM64_REG_PC,uc.reg_read(arm.UC_ARM64_REG_LR))
            for addr in (0xc29ea0,0xc29e70):r.uc.hook_add(UC_HOOK_CODE,callback,begin=addr,end=addr)
        stats=install_reference_touch_separation_groups(runtimes[1]);rng=random.Random(20261108109);a=runtimes[0]
        for case in range(4000):
            a.uc.mem_write(obj,rng.randbytes(a.heap-obj));a.write(obj+0x2d,'<B',case%16);a.write(obj+0x30,'<2Q',blobs,tracks)
            for i in range(15):a.write(obj+i*3,'<3B',i,rng.randrange(18),0)
            a.write(report+0x27,'<B',rng.randrange(20));group=case%4
            for i in range(20):
                p=tracks+i*0x1f0;a.write(p+0xf4,'<I',rng.randrange(8));a.write(p+0x125,'<B',rng.randrange(4));a.write(p+0x128,'<B',rng.randrange(2))
                a.write(blobs+i*64+0x2b,'<3B',rng.randrange(4),rng.randrange(2),rng.randrange(3))
            before=bytes(a.uc.mem_read(obj,a.heap-obj))
            for addr,args in [(0x5bf4f8,(obj,report)),(0x5bfa6c,(obj,out,group)),(0x5bf9d0,(obj,out,group))]:
                for r in runtimes:r.uc.mem_write(obj,before);r.call(addr,*args)
                self.assertEqual(bytes(a.uc.mem_read(obj,a.heap-obj)),bytes(runtimes[1].uc.mem_read(obj,a.heap-obj)),(case,addr))
            # The compiler inlines both selectors into ProcessSeparationGroups.
            for addr,stop in ((0x5bf740,0x5bf7a4),(0x5bf704,0x5bf6ec)):
                for r in runtimes:
                    r.uc.mem_write(obj,before)
                    for i,v in ((0,blobs),(22,1),(27,0x31),(23,out),(24,case%20),(25,tracks if addr==0x5bf740 else 0),(28,group),(29,out+0x40)):
                        r.uc.reg_write(getattr(arm,'UC_ARM64_REG_X'+str(i)),v)
                    r.uc.emu_start(addr,stop,count=1000)
                self.assertEqual(bytes(a.uc.mem_read(obj,a.heap-obj)),bytes(runtimes[1].uc.mem_read(obj,a.heap-obj)),(case,addr))
        for key,value in stats.items():self.assertGreater(value,0,key)

    def test_whole_group_processing(self):
        from stock_runtime import StockRuntime
        from reference_touch_separation_groups_hook import install_reference_touch_separation_groups
        from unicorn import UC_HOOK_CODE,arm64_const as arm
        runtimes=[StockRuntime(os.environ['DUO2_STOCK_LIBRARY']) for _ in range(2)];traces=[[],[]]
        addresses=[0xc29e70,0xc29e80,0xc29e90,0xc29ea0,0xc29eb0,0xc29ec0,0xc29ed0,0xc29ee0,0xc29ef0,0xc29f00]
        for r,trace in zip(runtimes,traces):
            obj,frame,tracks,blobs=[r.alloc(n) for n in (0x700,64,20*0x1f0,20*64)]
            r.write(r.read(0xc2e810,'<Q')[0],'<B',1)
            def callback(uc,address,size,unused,r=r,trace=trace):
                def reg(i):return uc.reg_read(getattr(arm,'UC_ARM64_REG_X'+str(i)))
                n={0xc29e70:2,0xc29e80:2,0xc29e90:5,0xc29ea0:1,0xc29eb0:4,0xc29ec0:5,0xc29ed0:4,0xc29ee0:7,0xc29ef0:2,0xc29f00:5}[address]
                payload=()
                if address==0xc29ee0:payload=(bytes(uc.mem_read(reg(3),20)),bytes(uc.mem_read(reg(5),20)),bytes(uc.mem_read(reg(6),104)))
                if address in (0xc29ec0,0xc29f00):payload=(bytes(uc.mem_read(reg(2),20)),)
                if address==0xc29ed0:payload=(bytes(uc.mem_read(reg(3),20)),)
                trace.append((address,tuple(reg(i) for i in range(n)),payload))
                if address==0xc29e70:uc.reg_write(arm.UC_ARM64_REG_X0,blobs+(reg(1)%20)*64)
                elif address==0xc29ea0:uc.reg_write(arm.UC_ARM64_REG_X0,case%21)
                elif address==0xc29e80:uc.reg_write(arm.UC_ARM64_REG_S0,0x40000000)
                elif address in (0xc29ec0,0xc29ed0):uc.reg_write(arm.UC_ARM64_REG_X0,(case if address==0xc29ec0 else case//3)%3)
                uc.reg_write(arm.UC_ARM64_REG_PC,uc.reg_read(arm.UC_ARM64_REG_LR))
            for addr in addresses:r.uc.hook_add(UC_HOOK_CODE,callback,begin=addr,end=addr)
        install_reference_touch_separation_groups(runtimes[1]);rng=random.Random(20261108110);a=runtimes[0]
        for case in range(2500):
            a.uc.mem_write(obj,rng.randbytes(a.heap-obj));a.write(obj+0x2d,'<B',case%5);a.write(obj+0x30,'<2Q',blobs,tracks);a.write(obj+0x68c,'<f',rng.uniform(0,500))
            for i in range(4):a.write(obj+i*3,'<3B',i,(case+i)%5,(case//5+i)%5)
            for i in range(20):
                p=tracks+i*0x1f0;a.write(p+0xf4,'<I',rng.randrange(8));a.write(p+0x125,'<B',rng.randrange(4));a.write(p+0x128,'<B',rng.randrange(2))
                a.write(blobs+i*64+0x2b,'<3B',rng.randrange(4),rng.randrange(2),rng.randrange(3))
            before=bytes(a.uc.mem_read(obj,a.heap-obj))
            for r,trace in zip(runtimes,traces):trace.clear();r.uc.mem_write(obj,before);r.call(0x5bf5a4,obj,frame)
            self.assertEqual(traces[0],traces[1],case)
            self.assertEqual(bytes(a.uc.mem_read(obj,a.heap-obj)),bytes(runtimes[1].uc.mem_read(obj,a.heap-obj)),case)

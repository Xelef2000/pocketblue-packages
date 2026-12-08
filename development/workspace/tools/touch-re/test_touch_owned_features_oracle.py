import importlib.util
import os
from pathlib import Path
import random
import struct
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'),'private oracle not supplied')
class OwnedFeatureOracleTests(unittest.TestCase):
    def test_composed_features_with_edges_pen_large_and_overflow(self):
        from oracle_touch_owned_features import install
        from unicorn import UC_HOOK_CODE,arm64_const as arm
        spec=importlib.util.spec_from_file_location('core',Path('/workspace/tools/touch-re/probe-core.py'))
        core=importlib.util.module_from_spec(spec);spec.loader.exec_module(core)
        r,base,_=core.initialize_core(os.environ['DUO2_STOCK_LIBRARY'])
        obj=base+2*0x19770
        cfg=r.read(obj+0x16608,'<Q')[0]
        heat=r.alloc(0xb900)
        # Return inside an ordinary wrapper so the oracle's return hook runs
        # before StockRuntime reaches its stop sentinel.
        wrapper=r.alloc(32)
        r.uc.mem_write(wrapper,struct.pack('<6IQ',0xa9bf7bfd,0x580000b0,0xd63f0200,
            0xa8c17bfd,0xd65f03c0,0xd503201f,0x5da0a0))
        def callback(uc,address,size,unused):
            uc.reg_write(arm.UC_ARM64_REG_PC,uc.reg_read(arm.UC_ARM64_REG_LR))
        r.uc.hook_add(UC_HOOK_CODE,callback,begin=0xc2a5e0,end=0xc2a5e0)
        stats=install(r);rng=random.Random(20261108121)
        for case in range(1500):
            r.uc.mem_write(heat,bytes(0xb900))
            data=bytearray([255])*(288*43)
            width,height=rng.randrange(1,13),rng.randrange(1,13)
            left,top=rng.randrange(31-width),rng.randrange(43-height)
            base_code=rng.randrange(10,90)
            for y in range(top,top+height):
                for x in range(left,left+width):
                    data[y*288+x]=min(150,base_code+3*abs(2*x-(2*left+width-1))+3*abs(2*y-(2*top+height-1)))
            r.uc.mem_write(heat,bytes(data))
            r.write(cfg+0xb4,'<2H',rng.choice((5,25,1000)),65535)
            r.write(cfg+0xe80,'<2H',rng.choice((8,50,1000)),rng.choice((4,30,1000)))
            r.write(obj+0x16532,'<H',0)
            r.write(obj+0x16548,'<2B',int(case%5==1),int(case%5==2))
            r.write(obj+0x16580,'<B',case%2)
            r.write(obj+0x19628,'<I',0)
            position=(left+(width-1)/2,top+(height-1)/2) if case%5==1 else (-1000.,-1000.)
            r.write(heat+0xb760,'<2f',*position)
            returned=r.call(0x5d9e64,obj,heat)
            if returned==0:r.call(wrapper,obj,heat)
        for field in ('calls','normal','large','rejected','errors'):
            self.assertGreater(stats[field],0,field)

import os
import random
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'),'private oracle not supplied')
class RegionOracleTests(unittest.TestCase):
    def test_region_and_whole_jitter(self):
        from stock_runtime import StockRuntime
        from reference_touch_region_hook import install_reference_touch_region
        from reference_touch_jitter_hook import install_reference_touch_jitter,FIELDS
        from unicorn import arm64_const as arm
        runtimes=[StockRuntime(os.environ['DUO2_STOCK_LIBRARY']) for _ in range(2)]
        for r in runtimes:
            obj,cfg,flags,projects,project=[r.alloc(n) for n in (0x200,0xb0,16,24,0x80)]
            r.write(0xd2e3d8,'<Q',cfg)
            r.write(r.symbol('_ZN17ProjectTuningMngr25mppProjectTuningMngrArrayE'),'<Q',projects)
        stats=install_reference_touch_region(runtimes[1])
        install_reference_touch_jitter(runtimes[1])
        rng=random.Random(2026110860)
        a=runtimes[0]
        for case in range(6000):
            a.uc.mem_write(obj,rng.randbytes(a.heap-obj))
            a.write(projects+16,'<Q',project)
            a.write(project+0x75,'<B',rng.randrange(2))
            a.write(project+0x18,'<2f',20.,40.)
            a.write(obj+0x38,'<2f',rng.choice([-1.,0.,9.999,10.,10.001,20.,21.]),rng.choice([-1.,0.,19.999,20.,20.001,40.,41.]))
            topology=rng.randrange(3)
            a.write(obj+0x198,'<I',topology)
            a.write(obj+0x1b0,'<Q',flags)
            a.write(flags,'<2B',rng.randrange(3),rng.randrange(3))
            for key,(off,fmt) in FIELDS.items():
                a.write(obj+off,'<'+fmt,rng.uniform(-5,5) if fmt=='f' else rng.randrange(4))
            a.write(obj+0xe8,'<I',rng.choice([0,7,8,9,0xffffffff]))
            a.write(obj+0xf2,'<H',rng.choice([0,1,65535]))
            a.write(obj+0x160,'<2f',rng.uniform(-5,5),rng.uniform(-5,5))
            for off in (0xc,0x2c,0x58,0x78):
                a.write(cfg+off,'<6f',*[rng.uniform(0,4) for _ in range(6)])
            a.write(cfg+0x98,'<f',rng.uniform(0,2))
            a.write(cfg+0x9c,'<B',rng.choice([0,1,2,255]))
            before=bytes(a.uc.mem_read(obj,a.heap-obj))
            source=rng.randrange(3)
            results=[]
            for r in runtimes:
                r.uc.mem_write(obj,before)
                r.call(0x5be548,obj+0x38,topology)
                results.append(r.uc.reg_read(arm.UC_ARM64_REG_X0))
                self.assertEqual(bytes(r.uc.mem_read(obj,r.heap-obj)),before)
                r.call(0x5c90c0,obj,source)
            self.assertEqual(results[0],results[1],case)
            self.assertEqual(bytes(a.uc.mem_read(obj,a.heap-obj)),bytes(runtimes[1].uc.mem_read(obj,a.heap-obj)),case)
        self.assertEqual(stats['calls'],12000)
        self.assertGreater(stats['joined'],0)
        self.assertEqual(set(stats['regions']),{0,1})

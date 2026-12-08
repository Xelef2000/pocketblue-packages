import os
import random
import struct
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'),'private oracle not supplied')
class DetectionProximityTests(unittest.TestCase):
    def test_whole_distance_helper(self):
        from stock_runtime import StockRuntime
        from reference_touch_detection_proximity_hook import install_reference_touch_detection_proximity
        from unicorn import arm64_const as arm
        runtimes=[StockRuntime(os.environ['DUO2_STOCK_LIBRARY']) for _ in range(2)]
        for r in runtimes:obj,changed=[r.alloc(n) for n in (0x19650,16)]
        stats=install_reference_touch_detection_proximity(runtimes[1])
        rng=random.Random(2026110881);a=runtimes[0]
        for case in range(6000):
            a.uc.mem_write(obj,rng.randbytes(a.heap-obj))
            a.uc.mem_write(obj+0xf0fa,bytes(range(256)))
            count=rng.randrange(1,12);active=0
            for slot in range(48):
                track=obj+0xf3e0+slot*0x25c
                status=rng.choice([0,1,1,2,3,4]) if slot<count else 0
                active+=status in (1,2)
                a.write(track+0x3c,'<I',status)
                a.write(track+0x259,'<B',rng.randrange(10))
                ring=a.read(track+0x259,'<B')[0]
                a.write(track+0x78+ring*0x30,'<I',rng.choice([0,1,1,2,4,5,5]))
                a.write(track,'<2f',rng.choice([-3.,0.,1.,3.,5.,8.])+rng.choice([0.,0.125]),rng.choice([-3.,0.,1.,4.,8.]))
                a.write(track+0x24,'<4H',rng.randrange(4),rng.randrange(4),rng.randrange(4,10),rng.randrange(4,10))
                a.write(track+0x30,'<H',slot)
                a.write(obj+0xca99+slot*0xb0,'<B',rng.randrange(4))
            a.write(obj+0x16520,'<B',active)
            a.write(obj+0x16581,'<2B',rng.randrange(2),rng.randrange(2))
            for y in range(10):a.uc.mem_write(obj+y*0x120,bytes(rng.randrange(6) for _ in range(10)))
            target=obj+0xf3e0+rng.randrange(count)*0x25c
            radius=rng.choice([-2.,0.,0.5,1.,1.4142135381698608,2.,4.,8.,16.])
            before=bytes(a.uc.mem_read(obj,a.heap-obj))
            for r in runtimes:
                r.uc.mem_write(obj,before)
                r.uc.reg_write(arm.UC_ARM64_REG_S0,struct.unpack('<I',struct.pack('<f',radius))[0])
                r.call(0x5e2ecc,obj,target,changed)
            self.assertEqual(bytes(a.uc.mem_read(obj,a.heap-obj)),bytes(runtimes[1].uc.mem_read(obj,a.heap-obj)),case)
        self.assertEqual(stats['calls'],6000)
        for key,value in stats.items():self.assertGreater(value,0,key)

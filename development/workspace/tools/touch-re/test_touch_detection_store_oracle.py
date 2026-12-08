import os
import random
import struct
import unittest
from touch_detection_store import DetectionStore,OtfcContext


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'),'private oracle not supplied')
class DetectionStoreOracleTests(unittest.TestCase):
    def test_stateful_lifecycle_and_history_against_native(self):
        from stock_runtime import StockRuntime
        r=StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        obj,blob,cfg,frame,policy,radius=(r.alloc(n) for n in (0x19650,0xb0,32,16,32,16))
        r.write(obj+0x16608,'<Q',cfg);r.write(obj+0x16538,'<Q',frame)
        r.write(obj+0x16610,'<Q',policy);r.write(obj+0x19600,'<Q',radius)
        r.write(r.symbol('g_EosTraceLoggingSeverity'),'<I',0)
        store=DetectionStore();otfc=OtfcContext(False,1.,2,(10,10),100)
        rng=random.Random(20261108124)
        for case in range(5000):
            incoming=bytearray(rng.randbytes(0xb0))
            struct.pack_into('<3f',incoming,0x24,rng.uniform(0,30),rng.uniform(0,42),rng.uniform(.1,5.))
            struct.pack_into('<4H',incoming,0x30,1,2,rng.randrange(2,30),rng.randrange(3,42))
            struct.pack_into('<H',incoming,0x38,rng.randrange(1,100));incoming[0x40]=rng.choice((1,1,1,5))
            incoming[0x48:0x4c]=bytes(rng.randrange(2) for _ in range(4));incoming[0x4e]=rng.randrange(5)
            struct.pack_into('<4f',incoming,0xa0,*(rng.uniform(-10,10) for _ in range(4)))
            r.uc.mem_write(blob,bytes(incoming))
            strength=rng.choice((0.,.1,.5,1.));threshold=.1
            r.write(obj+0xc590+incoming[0x4c]*4,'<f',strength);r.write(cfg+12,'<f',threshold)
            strength=r.read(obj+0xc590+incoming[0x4c]*4,'<f')[0];threshold=r.read(cfg+12,'<f')[0]
            detection_count=rng.randrange(4);frame_flags=rng.randrange(256)
            r.write(obj+0xf3de,'<B',detection_count);r.write(frame+8,'<B',frame_flags)
            r.write(radius,'<f',rng.random());weight=r.read(radius,'<f')[0]
            otfc.enabled=bool(case%2);otfc.threshold=1.;otfc.delay=case%5;otfc.limits=(10,12)
            r.write(policy,'<f',otfc.threshold);r.write(policy+10,'<H',int(otfc.enabled))
            r.write(policy+13,'<3B',otfc.delay,*otfc.limits);r.write(obj+0x1662d,'<B',otfc.quality_limit)
            if case%10==0:otfc.aggregate=(65535,0,65535,0);otfc.allowed=(1,1,1)
            r.write(obj+0x16620,'<4H',*otfc.aggregate);r.write(obj+0x1662a,'<3B',*otfc.allowed)
            index=rng.randrange(48);track=obj+0xf3e0+index*0x25c
            operation=rng.randrange(5)
            if operation==0:
                store.open(bytes(incoming),strength=strength,threshold=threshold,detection_count=detection_count,frame_flags=frame_flags)
                r.call(0x5e71ec,obj,blob)
            elif operation==1 and store.status(index):
                store.update(index,bytes(incoming),detection_count=detection_count,weight=weight,frame_flags=frame_flags,otfc=otfc)
                r.call(0x5e7a28,obj,track,blob)
            elif operation==2:
                status=rng.randrange(6);store.set_status(index,status);r.call(0x5e119c,obj,track,status)
            elif operation==3:
                kind=rng.randrange(9);store.set_kind(index,kind);r.call(0x5db158,obj,track,kind)
            else:
                flag=rng.randrange(3);store.tick_counters(index,flag);r.call(0x5e2758,obj,track,flag)
            self.assertEqual(bytes(r.uc.mem_read(obj+0xf3e0,48*0x25c)),b''.join(store.records),('records',case,operation))
            self.assertEqual(r.read(obj+0x16520,'<2B'),(store.active,store.allocated),('counts',case))
            self.assertEqual(r.read(obj+0x16620,'<4H'),otfc.aggregate,('aggregate',case))
            self.assertEqual(r.read(obj+0x1662a,'<3B'),otfc.allowed,('allowed',case))

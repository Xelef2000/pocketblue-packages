import os
import random
import struct
import unittest
from touch_detection_store import DetectionStore,OtfcContext
from touch_detection_matching import MatchingProfile,match_detections


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'),'private oracle not supplied')
class MatchingOracleTests(unittest.TestCase):
    def test_whole_matching_and_store(self):
        from stock_runtime import StockRuntime
        r=StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        obj,cfg,frame,policy,radius=(r.alloc(n) for n in (0x19650,0x900,16,32,16))
        r.write(obj+0x16608,'<Q',cfg);r.write(obj+0x16538,'<Q',frame)
        r.write(obj+0x16610,'<Q',policy);r.write(obj+0x19600,'<Q',radius)
        r.write(r.symbol('g_EosTraceLoggingSeverity'),'<I',0)
        rng=random.Random(20261108125)
        profile=MatchingProfile((2.,3.),400,5.,8.,.5,.5,(1.,)*256)
        r.write(obj+0x165d0,'<2f',*profile.scale);r.write(obj+0x19608,'<f',400.)
        r.write(cfg+0x8dc,'<2f',profile.normal_limit,profile.special_limit)
        r.write(cfg+12,'<f',profile.open_threshold);r.write(radius,'<f',profile.update_weight)
        r.write(obj+0xc590,'<256f',*profile.signals)
        store=DetectionStore();otfc=OtfcContext(False,1.,2,(10,10),100)
        paths=set()
        for case in range(1500):
            # Periodic resets exercise empty storage and large matrices, with holes.
            if case%20==0:
                store=DetectionStore();r.uc.mem_write(obj+0xf3e0,b''.join(store.records));r.write(obj+0x16520,'<2B',0,0)
            for index in range(48):
                if store.status(index) and rng.random()<.08:
                    store.set_status(index,0);r.call(0x5e119c,obj,obj+0xf3e0+index*0x25c,0)
            count=rng.choice((0,1,2,4,16,33,48));blobs=[]
            for index in range(count):
                blob=bytearray(0xb0)
                struct.pack_into('<3f',blob,0x24,rng.uniform(0,30),rng.uniform(0,42),rng.uniform(.1,5.))
                struct.pack_into('<4H',blob,0x30,1,2,10,12);struct.pack_into('<H',blob,0x38,10)
                blob[0x40]=rng.choice((1,1,1,4));blob[0x41]=int(rng.random()>.1)
                blobs.append(bytes(blob))
            count=sum(bool(b[0x41]) and b[0x40]&254!=4 for b in blobs)
            r.uc.mem_write(obj+0xca58,b''.join(blobs)+bytes((48-len(blobs))*0xb0))
            previous=rng.randrange(3);flags=rng.randrange(2)
            r.write(obj+0xf3de,'<2B',count,previous);r.write(frame+8,'<B',flags)
            actions=match_detections(store,blobs,profile=profile,previous_count=previous,frame_flags=flags,otfc=otfc)
            paths.update(a[0] for a in actions)
            r.call(0x5dde40,obj)
            actual=bytes(r.uc.mem_read(obj+0xf3e0,48*0x25c));expected=b''.join(store.records)
            if actual!=expected:
                off=next(i for i,(a,b) in enumerate(zip(actual,expected)) if a!=b)
                self.fail((case,count,off//0x25c,hex(off%0x25c),actual[off:off+16].hex(),expected[off:off+16].hex(),actions))
            self.assertEqual(r.read(obj+0x16520,'<2B'),(store.active,store.allocated),case)
        self.assertEqual(paths,{'open','replace','update','unmatched'})

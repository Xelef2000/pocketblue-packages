import os
import random
import struct
import unittest
from touch_detection_store import DetectionStore
from touch_owned_cleaner import CleanerProfile,clean_track


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'),'private oracle not supplied')
class CleanerOracleTests(unittest.TestCase):
    def test_complete_cleaner_with_owned_storage(self):
        from stock_runtime import StockRuntime
        r=StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        obj,cfg,frame=(r.alloc(n) for n in (0x19650,0xea0,16))
        r.write(obj+0x16608,'<Q',cfg);r.write(obj+0x16538,'<Q',frame)
        r.write(obj+0xc590,'<256f',*([1.]*256))
        rng=random.Random(20261108129);reasons=set();overrides=set()
        for case in range(5000):
            profile=CleanerProfile(rng.randrange(3),1,20,-10.,-5.,4.,1,2,3,4,1,-50,5,2)
            r.write(cfg+0xe0c,'<3B',profile.posture_extra,profile.min_age,profile.max_age)
            r.write(cfg+0xe00,'<3f',profile.evidence_threshold,profile.pen_evidence_threshold,profile.distance_limit)
            r.write(cfg+0xe11,'<5B',profile.contrast_blob,profile.contrast_normal,profile.contrast_posture,profile.contrast_pen,profile.minimum_area)
            r.write(cfg+0xcb4,'<h',profile.low_threshold);r.write(cfg+0xe10,'<B',profile.streak_limit);r.write(cfg+0xe0f,'<B',profile.age_limit)
            store=DetectionStore();index=rng.randrange(48);record=bytearray(0x25c);record[0x259]=rng.randrange(10)
            struct.pack_into('<H',record,0x2c,rng.randrange(1,25));struct.pack_into('<2f',record,0x50,rng.uniform(0,50),rng.uniform(0,6))
            struct.pack_into('<H',record,0x250,rng.randrange(10));struct.pack_into('<H',record,0x254,rng.randrange(5))
            for ring in range(10):
                struct.pack_into('<4fI',record,0x68+ring*0x30,*(rng.uniform(-120,20) for _ in range(4)),rng.choice((4,4,4,1,2)))
            store.records[index]=bytes(record)
            incoming=bytearray(0xb0);incoming[0x49]=rng.randrange(2)
            r.uc.mem_write(obj+0xca58,bytes(incoming));ptr=obj+0xf3e0+index*0x25c;r.uc.mem_write(ptr,bytes(record))
            posture=rng.randrange(3);flag=rng.randrange(2);position=(rng.uniform(-5,5),rng.uniform(-5,5))
            r.write(obj+0x16580,'<B',posture);r.write(frame,'<2fB',*position,flag);position=r.read(frame,'<2f')
            reason,override=clean_track(store,index,incoming,profile=profile,posture=posture,frame_flag=flag,frame_position=position,signals=(1.,)*256,palm_lookup=lambda record:False)
            reasons.add(reason);overrides.add(override)
            r.call(0x5e6be8,obj,ptr)
            self.assertEqual(bytes(r.uc.mem_read(ptr,0x25c)),store.records[index],case)
        self.assertIn('palm-check',reasons);self.assertIn('streak',overrides)

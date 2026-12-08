import os
import random
import struct
import unittest
from touch_detection_store import DetectionStore
from touch_detection_evidence import TransitionProfile,ReliefProfile,transition,refresh_rectangle,relief_evidence


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'),'private oracle not supplied')
class EvidenceOracleTests(unittest.TestCase):
    def test_owned_relief_and_transitions(self):
        from stock_runtime import StockRuntime
        from unicorn import arm64_const as arm
        r=StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        obj,blob,cfg,region=(r.alloc(n) for n in (0x19650,0xb0,0x1100,16))
        r.write(obj+0x16608,'<Q',cfg);r.write(obj+0xc588,'<Q',region)
        rng=random.Random(20261108128)
        for case in range(2000):
            profiles=tuple(ReliefProfile(tuple(rng.randrange(-10,11) for _ in range(4)),rng.randrange(2),rng.randrange(20),rng.randrange(20),rng.randrange(10)) for _ in range(6))
            store=DetectionStore()
            for i in range(48):
                record=bytearray(0x25c);status=rng.randrange(5)
                struct.pack_into('<I',record,0x3c,status);struct.pack_into('<H',record,0x2c,rng.randrange(20));record[0x259]=rng.randrange(10)
                struct.pack_into('<2f',record,0,rng.uniform(-2,32),rng.uniform(-2,44));struct.pack_into('<2f',record,0x1c,rng.uniform(-2,2),rng.uniform(-2,2))
                for j in range(10):
                    struct.pack_into('<4fI',record,0x68+j*0x30,*(rng.uniform(-100,100) for _ in range(4)),rng.randrange(6))
                    struct.pack_into('<4f',record,0x80+j*0x30,-1.,-1.,31.,43.)
                store.records[i]=bytes(record);store.allocated+=status!=0;store.active+=status in (1,2)
            incoming=bytearray(0xb0);incoming[0x48]=rng.randrange(3);struct.pack_into('<4H',incoming,0x30,1,2,10,12)
            r.uc.mem_write(blob,bytes(incoming));r.uc.mem_write(obj+0xf3e0,b''.join(store.records));r.write(obj+0x16520,'<2B',store.active,store.allocated)
            for i,p in enumerate(profiles):r.write(cfg+0xd84+i*16,'<4h4B',*p.offsets,p.enabled,p.age_limit,p.double_age,p.padding)
            index=rng.randrange(48);ptr=obj+0xf3e0+index*0x25c
            refresh_rectangle(store,index,incoming,profiles=profiles);r.call(0x5e61bc,obj,ptr,blob)
            relief_evidence(store,index,incoming,profiles=profiles);r.call(0x5e6240,obj,ptr,blob)
            self.assertEqual(bytes(r.uc.mem_read(obj+0xf3e0,48*0x25c)),b''.join(store.records),('relief',case))
            current=store.snapshot(index).kind;target=rng.randrange(4)
            profile=TransitionProfile(tuple(rng.randrange(-20,21) for _ in range(4)),tuple(rng.randrange(-20,21) for _ in range(4)),rng.randrange(-20,21),rng.randrange(-10,11),rng.randrange(12),rng.randrange(12),rng.randrange(3),rng.randrange(3))
            selected=cfg+current*0xc0+target*0x30
            r.write(selected+0x900,'<4i',*profile.history_margins);r.write(selected+0x914,'<4i',*profile.direct_margins)
            r.write(selected+0x924,'<hb4B',profile.minimum,profile.local_offset,profile.depth,profile.direct_age,profile.permitted,profile.extra_depth)
            posture=rng.randrange(3);offset=rng.randrange(-10,11);virtual=(rng.randrange(3),0,20,0,20)
            r.write(obj+0x16580,'<B',posture);r.write(cfg+0x8f2,'<b',offset);r.write(region,'<5B',*virtual)
            for use_history,address in ((False,0x5e64bc),(True,0x5e674c)):
                expected=transition(store.records[index],incoming,target,profile=profile,posture=posture,posture_offset=offset,virtual_region=virtual,use_history=use_history)
                r.call(address,obj,ptr,blob,target)
                self.assertEqual(bool(r.uc.reg_read(arm.UC_ARM64_REG_X0)&1),expected,('transition',case,use_history))

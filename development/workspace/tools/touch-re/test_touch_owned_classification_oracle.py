import os
import random
import struct
import unittest
from touch_detection_store import DetectionStore
from touch_owned_classification import classify_tracks
from oracle_touch_class_policy import read_policy


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'),'private oracle not supplied')
class ClassificationOracleTests(unittest.TestCase):
    def test_complete_classification_pass(self):
        from stock_runtime import StockRuntime
        r=StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        obj,cfg,frame=(r.alloc(n) for n in (0x19650,0x1100,16))
        r.write(obj+0x16608,'<Q',cfg);r.write(obj+0x16538,'<Q',frame)
        r.write(r.symbol('g_EosTraceLoggingSeverity'),'<I',0)
        rng=random.Random(20261108130)
        for case in range(1000):
            r.uc.mem_write(cfg,bytes(0x1100))
            for current in range(6):
                for target in range(4):
                    p=cfg+current*0xc0+target*0x30
                    r.write(p+0x900,'<4i',*(rng.randrange(-20,21) for _ in range(4)))
                    r.write(p+0x914,'<4i',*(rng.randrange(-20,21) for _ in range(4)))
                    r.write(p+0x924,'<hb4B',rng.randrange(-20,21),rng.randrange(-10,11),rng.randrange(12),rng.randrange(12),rng.randrange(2),rng.randrange(3))
            for i in range(6):
                r.write(cfg+0xd84+i*16,'<4h4B',*(rng.randrange(-10,11) for _ in range(4)),rng.randrange(2),20,10,3)
                r.write(cfg+0xde4+i*2,'<H',0);r.write(cfg+0xdf4+i*2,'<H',100)
            r.write(cfg+0xe00,'<3f',-10.,-5.,4.);r.write(cfg+0xe0c,'<10B',1,1,20,2,5,1,2,3,4,1)
            r.write(cfg+0x8e4,'<2f',.1,.5);r.write(cfg+0x8ec,'<2H',5,2);r.write(cfg+0x8f2,'<bB',2,3)
            r.write(cfg+0xe1c,'<4h',1,2,3,4);r.write(cfg+0xe28,'<4h',4,3,2,1)
            r.write(cfg+0xe64,'<2HB',10,4,1);r.write(cfg+0x8d8,'<B',case%2)
            signals=(1.,)*256;r.write(obj+0xc590,'<256f',*signals)
            store=DetectionStore();blobs=[]
            for i in range(48):
                blob=bytearray(0xb0);struct.pack_into('<4H',blob,0x30,1,2,10,12);blob[0x43]=int(rng.random()<.1);blob[0x48]=rng.randrange(2);blob[0x49]=rng.randrange(2);blobs.append(bytes(blob))
                record=bytearray(0x25c);status=rng.choice((0,1,1,1,2,3,4));ring=rng.randrange(10)
                struct.pack_into('<I',record,0x3c,status);record[0x259]=ring
                struct.pack_into('<3H',record,0x2c,rng.choice((1,1,2,5,10,20)),rng.randrange(30),i)
                struct.pack_into('<H',record,0x254,rng.randrange(30));record[0x40:0x45]=bytes(rng.randrange(2) for _ in range(5))
                struct.pack_into('<2f',record,0,rng.uniform(0,30),rng.uniform(0,42));struct.pack_into('<2f',record,0x1c,rng.uniform(-2,2),rng.uniform(-2,2))
                for j in range(10):struct.pack_into('<4fI',record,0x68+j*0x30,*(rng.uniform(-50,50) for _ in range(4)),rng.randrange(6))
                store.records[i]=bytes(record);store.active+=status in (1,2);store.allocated+=status!=0
            r.uc.mem_write(obj+0xca58,b''.join(blobs));r.uc.mem_write(obj+0xf3e0,b''.join(store.records));r.write(obj+0x16520,'<2B',store.active,store.allocated)
            posture,noise,flag=rng.randrange(2),rng.randrange(2),rng.randrange(2);count=rng.randrange(3)
            r.write(obj+0x16580,'<B',posture);r.write(obj+0x16534,'<B',noise);r.write(obj+0xf3de,'<B',count)
            r.write(obj+0x19630,'<B',case%2);r.write(frame,'<2fB',5.,5.,flag)
            profile=read_policy(r,obj)
            classify_tracks(store,blobs,profile=profile,signals=signals,posture=posture,high_noise=noise,frame_flag=flag,
                frame_position=(5.,5.),detection_count=count,palm_lookup=lambda record:False,palm_write=lambda blob,flag:None)
            r.call(0x5de294,obj)
            actual=bytes(r.uc.mem_read(obj+0xf3e0,48*0x25c));expected=b''.join(store.records)
            if actual!=expected:
                off=next(i for i,(a,b) in enumerate(zip(actual,expected)) if a!=b)
                self.fail((case,off//0x25c,hex(off%0x25c),actual[off:off+16].hex(),expected[off:off+16].hex()))

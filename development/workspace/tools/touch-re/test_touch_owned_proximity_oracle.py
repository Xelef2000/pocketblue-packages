import os
import random
import struct
import unittest
from touch_detection_store import DetectionStore
from touch_owned_proximity import propagate_proximity


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'),'private oracle not supplied')
class ProximityOracleTests(unittest.TestCase):
    def test_whole_propagation(self):
        from stock_runtime import StockRuntime
        r=StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        obj,frame,cfg,radii_ptr=(r.alloc(n) for n in (0x19650,0xb900,0xea0,16))
        r.write(obj+0x16608,'<Q',cfg);r.write(obj+0x16588,'<Q',radii_ptr)
        r.write(r.symbol('g_EosTraceLoggingSeverity'),'<I',0)
        radii=(2.,4.,6.);r.write(radii_ptr,'<3f',*radii);r.write(cfg+0x8f0,'<H',10)
        labels=bytes([1])*(288*156);parents=bytes(range(256));r.uc.mem_write(obj,labels);r.uc.mem_write(obj+0xf0fa,parents)
        rng=random.Random(20261108135)
        for case in range(2000):
            store=DetectionStore();blobs=[]
            for i in range(48):
                blob=bytearray(0xb0);blob[0x41]=1;blobs.append(bytes(blob))
                record=bytearray(0x25c);status=rng.choice((0,0,1,2,3,4));ring=rng.randrange(10)
                struct.pack_into('<I',record,0x3c,status);record[0x259]=ring
                struct.pack_into('<2f',record,0,rng.uniform(0,15),rng.uniform(0,15));struct.pack_into('<4H',record,0x24,1,1,4,4)
                struct.pack_into('<3H',record,0x2c,rng.randrange(1,20),16,i);struct.pack_into('<H',record,0x34,rng.randrange(12));record[0x45]=rng.randrange(11)
                for j in range(10):struct.pack_into('<I',record,0x78+j*0x30,rng.randrange(6))
                store.records[i]=bytes(record);store.active+=status in (1,2);store.allocated+=status!=0
            r.uc.mem_write(obj+0xca58,b''.join(blobs));r.uc.mem_write(obj+0xf3e0,b''.join(store.records));r.write(obj+0x16520,'<2B',store.active,store.allocated)
            source,orientation,frame_mode=rng.randrange(3),rng.randrange(3),rng.randrange(3);palms,proximity=rng.randrange(3),rng.randrange(3)
            r.write(obj+0x16535,'<B',source);r.write(obj+0x19639,'<B',orientation);r.write(frame+0xb7cc,'<I',frame_mode)
            r.write(obj+0x16581,'<2B',palms,proximity)
            propagate_proximity(store,blobs,radii=radii,age_limit=10,source=source,orientation_count=orientation,frame_mode=frame_mode,
                labels=labels,parents=parents,palm_count=palms,proximity_count=proximity,palm_lookup=lambda record:False)
            r.call(0x5def84,obj,frame)
            actual=bytes(r.uc.mem_read(obj+0xf3e0,48*0x25c));expected=b''.join(store.records)
            if actual!=expected:
                off=next(i for i,(a,b) in enumerate(zip(actual,expected)) if a!=b)
                self.fail((case,off//0x25c,hex(off%0x25c),actual[off:off+16].hex(),expected[off:off+16].hex()))

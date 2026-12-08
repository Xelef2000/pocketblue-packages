import os
import random
import struct
import unittest
from touch_detection_store import DetectionStore,OtfcContext
from touch_palm_state import PalmState,PalmProfile
from touch_detector_prepare import PendingState,prepare_detector


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'),'private oracle not supplied')
class PrepareOracleTests(unittest.TestCase):
    def test_whole_prepare_records_maps_and_pending(self):
        from stock_runtime import StockRuntime
        r=StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        obj,frame,cfg,params,settings=(r.alloc(n) for n in (0x19650,0xb900,0xea0,32,64))
        for offset,pointer in ((0x16608,cfg),(0x16610,params),(0x16618,settings)):r.write(obj+offset,'<Q',pointer)
        r.write(r.symbol('_ZGVZN25TouchProcessingSharedData8InstanceEvE8instance'),'<B',1)
        rng=random.Random(20261108132)
        for case in range(2000):
            store=DetectionStore()
            for i in range(48):
                record=bytearray(rng.randbytes(0x25c));status=rng.randrange(5);ring=rng.randrange(10)
                struct.pack_into('<I',record,0x3c,status);record[0x259]=ring
                for j in range(10):struct.pack_into('<I',record,0x78+j*0x30,rng.randrange(6))
                store.records[i]=bytes(record);store.active+=status in (1,2);store.allocated+=status!=0
            r.uc.mem_write(obj+0xf3e0,b''.join(store.records));r.write(obj+0x16520,'<2B',store.active,store.allocated)
            palm=PalmState(PalmProfile(True,100,21,15,1,(30,42),2,25,0))
            palm.first=rng.randbytes(2808);palm.second=rng.randbytes(2808);palm.map_remaining=rng.randrange(256)
            palm.map_previous=rng.randrange(65536);palm.previous=rng.randrange(65536);palm.remaining=rng.randrange(26)
            r.uc.mem_write(obj+0xaf80,palm.first);r.uc.mem_write(obj+0xba78,palm.second)
            r.write(obj+0x16528,'<2H',21,15);r.write(obj+0x1652c,'<H',100);r.write(obj+0x1652f,'<2B',palm.map_remaining,1)
            r.write(obj+0x16630,'<H',palm.map_previous);r.write(obj+0x1657a,'<H',palm.remaining);r.write(obj+0x1657e,'<H',palm.previous)
            r.write(cfg+0xe7a,'<H',25);r.write(cfg+0xe98,'<B',0);r.write(cfg+0xe78,'<H',100)
            otfc=OtfcContext(bool(case%2),1.,2,(10,10),100);pending=PendingState(rng.randrange(65536))
            limit=rng.randrange(65536);gate=rng.randrange(256)
            r.write(params+8,'<HHB',limit,int(otfc.enabled),gate);r.write(obj+0x16628,'<H',pending.counter)
            r.write(obj+0x16620,'<4H',*otfc.aggregate);r.write(obj+0x1662a,'<3B',*otfc.allowed)
            noise=tuple(rng.randrange(200) for _ in range(rng.randrange(17)));sequence=rng.randrange(65536);pen=rng.randrange(3);source=rng.randrange(3)
            r.write(frame+0xb6a8,'<H',sequence);r.write(frame+0xb769,'<B',pen);r.write(frame+0xb6e5,'<B',source)
            r.write(frame+0xb6c3,'<B',len(noise))
            if noise:r.write(frame+0xb6c4,'<'+str(len(noise))+'H',*noise)
            expected=prepare_detector(store,palm,otfc,pending,sequence=sequence,noise=noise,pen=pen,source=source,pending_limit=limit,pending_gate=gate,high_noise_threshold=100)
            r.call(0x5d9bc8,obj,frame)
            self.assertEqual(bytes(r.uc.mem_read(obj+0xf3e0,48*0x25c)),b''.join(store.records),case)
            self.assertEqual(r.read(obj+0x16532,'<HB'),expected,case)
            self.assertEqual(r.read(obj+0x16620,'<4H'),otfc.aggregate,case);self.assertEqual(r.read(obj+0x1662a,'<3B'),otfc.allowed,case)
            self.assertEqual(r.read(obj+0x16628,'<H')[0],pending.counter,case)
            self.assertEqual(bytes(r.uc.mem_read(obj+0xaf80,2808)),palm.first,case);self.assertEqual(bytes(r.uc.mem_read(obj+0xba78,2808)),palm.second,case)
            self.assertEqual(r.read(obj+0x1657a,'<3H'),(palm.remaining,palm.current,palm.previous),case)
            self.assertEqual(r.read(obj+0x16580,'<B')[0],palm.active,case)

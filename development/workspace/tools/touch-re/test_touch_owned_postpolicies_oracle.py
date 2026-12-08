import os
import random
import struct
import unittest
from touch_detection_store import DetectionStore
from touch_owned_postpolicies import GripProfile,reject_grip,mark_terminal,suspend_active,pad_centers


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'),'private oracle not supplied')
class PostpoliciesOracleTests(unittest.TestCase):
    def test_composed_grip_terminal_suspension_padding(self):
        from stock_runtime import StockRuntime
        from unicorn import UC_HOOK_CODE,arm64_const as arm
        r=StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        obj,frame,cfg,settings=(r.alloc(n) for n in (0x19650,0xb900,0xea0,32))
        r.write(obj+0x16608,'<Q',cfg);r.write(obj+0x16538,'<Q',frame+0xb7d0);r.write(obj+0xc570,'<Q',settings)
        r.write(r.symbol('g_EosTraceLoggingSeverity'),'<I',0);r.write(r.symbol('_ZGVZN25TouchProcessingSharedData8InstanceEvE8instance'),'<B',1)
        def skip(uc,address,size,unused):uc.reg_write(arm.UC_ARM64_REG_PC,uc.reg_read(arm.UC_ARM64_REG_LR))
        # Pen/proximity and output assembly are outside this composed test.
        for address in (0xc2a730,0xc2a740,0xc2a780,0xc2a790):r.uc.hook_add(UC_HOOK_CODE,skip,begin=address,end=address)
        grip=GripProfile(True,3,3,30,42,3)
        for symbol,fmt,values in (('_ZN13GripRejection25mIsGripRejectionSupportedE','<B',(1,)),('_ZN13GripRejection35mNumOfAntsFromBordersForSpecialAreaE','<2B',(3,3)),('_ZN13GripRejection14mNumOfLongAntsE','<H',(42,)),('_ZN13GripRejection28mNumOfAntsToIgnoreFromBottomE','<B',(3,)),('_ZN13GripRejection15mNumOfShortAntsE','<H',(30,))):r.write(r.symbol(symbol),fmt,*values)
        r.write(obj+0x16524,'<2H',42,30);r.write(obj+0xc580,'<f',.5)
        signals=(0.,)+(1.,)*255;r.write(obj+0xc590,'<256f',*signals)
        config=bytearray(0xe64);config[0xe5d:0xe63]=bytes((1,20,3,10,0,0));r.uc.mem_write(cfg,bytes(config))
        labels=bytes([1])*(288*156);parents=bytes(range(256));heat=labels
        rng=random.Random(20261108134)
        for case in range(2000):
            r.uc.mem_write(obj,labels);r.uc.mem_write(obj+0xf0fa,parents);r.uc.mem_write(frame,heat)
            store=DetectionStore();blobs=[]
            for i in range(48):
                blob=bytearray(0xb0);struct.pack_into('<4H',blob,0x30,1,1,4,4);blob[0x41]=1;blob[0x49]=rng.randrange(2);blob[0x4a]=rng.randrange(2);blob[0x4c]=1;blobs.append(bytes(blob))
                record=bytearray(0x25c);status=rng.randrange(5);ring=rng.randrange(10);struct.pack_into('<I',record,0x3c,status);record[0x259]=ring
                struct.pack_into('<2f',record,0,rng.uniform(0,30),rng.uniform(0,42));struct.pack_into('<3H',record,0x2c,rng.randrange(1,25),rng.randrange(40),i)
                record[0x47]=rng.randrange(2);record[0x256]=1;record[0x257]=rng.randrange(2)
                record[0x58]=rng.randrange(2);struct.pack_into('<I',record,0x5c,rng.randrange(6))
                for j in range(10):struct.pack_into('<4fI',record,0x68+j*0x30,20.,0.,20.,0.,rng.randrange(6))
                store.records[i]=bytes(record);store.active+=status in (1,2);store.allocated+=status!=0
            r.uc.mem_write(obj+0xca58,b''.join(blobs));r.uc.mem_write(obj+0xf3e0,b''.join(store.records));r.write(obj+0x16520,'<2B',store.active,store.allocated)
            count=rng.randrange(5);posture=rng.randrange(2);flag=rng.randrange(2)
            r.write(obj+0xf3de,'<B',count);r.write(obj+0x16580,'<B',posture);r.write(frame+0xb7d0,'<2fB',5.,5.,flag)
            reject_grip(store,count,profile=grip);mark_terminal(store)
            suspend_active(store,blobs,configuration=config,posture=posture,frame_position=(5.,5.),frame_flag=flag,palm_lookup=lambda record:False)
            expected_labels=pad_centers(store,blobs,labels=labels,heat=heat,parents=parents,signals=signals,dimensions=(30,42),ratio=.5,baseline=0.,virtual_baseline=0.,high_noise=0)
            r.call(0x5dacbc,obj,frame)
            actual=bytes(r.uc.mem_read(obj+0xf3e0,48*0x25c));expected=b''.join(store.records)
            if actual!=expected:
                off=next(i for i,(a,b) in enumerate(zip(actual,expected)) if a!=b)
                self.fail((case,off//0x25c,hex(off%0x25c),actual[off:off+16].hex(),expected[off:off+16].hex()))
            self.assertEqual(bytes(r.uc.mem_read(obj,288*156)),expected_labels,case)
            self.assertEqual(r.read(obj+0x16520,'<2B'),(store.active,store.allocated),case)

import os
import random
import struct
import unittest
from touch_tracker_routing import insert_group
from touch_tracker_groups import merged_report,squared_distance


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'),'private oracle not supplied')
class TrackerGroupInputOracleTests(unittest.TestCase):
    def test_group_insertion_capacity_and_retained_bytes(self):
        from stock_runtime import StockRuntime
        r=StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        obj,report=r.alloc(128),r.alloc(52)
        rng=random.Random(20261108181)
        for case in range(3000):
            buffer=bytearray(rng.randbytes(48));buffer[0x2d]=case%16
            for i in range(15):buffer[3*i]=i;buffer[3*i+1]=rng.randrange(17)
            incoming=bytearray(rng.randbytes(52));incoming[0x27]=rng.randrange(20)
            r.uc.mem_write(obj,bytes(buffer));r.uc.mem_write(report,bytes(incoming))
            expected=insert_group(incoming,buffer)
            r.call(0x5bf4f8,obj,report)
            self.assertEqual(bytes(r.uc.mem_read(obj,48)),bytes(buffer),case)
            self.assertEqual(bytes(r.uc.mem_read(report,52)),expected,case)

    def test_fast_merged_report_and_distance(self):
        from stock_runtime import StockRuntime
        from unicorn import UC_HOOK_CODE,arm64_const as arm
        from reference_touch_velocity_hook import get_float
        r=StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        obj,group,indices,track,frame,detected,reports,fast,general=[r.alloc(n) for n in (128,16,8,0x1f0,64,128,156,32,128)]
        r.write(obj+0x30,'<Q',detected);r.write(detected,'<Q',reports)
        r.write(obj+0x40,'<2Q',fast,general)
        r.write(fast+4,'<f',5.);r.write(fast+9,'<B',255)
        r.write(track+0x70,'<f',10.);r.write(track+0x107,'<B',0)
        captured=[]
        def callback(uc,address,size,unused):
            ptr=uc.reg_read(arm.UC_ARM64_REG_X2)
            captured.append((bytes(uc.mem_read(ptr,52)),get_float(uc,arm.UC_ARM64_REG_S0),uc.reg_read(arm.UC_ARM64_REG_X4)))
            uc.reg_write(arm.UC_ARM64_REG_PC,uc.reg_read(arm.UC_ARM64_REG_LR))
        r.uc.hook_add(UC_HOOK_CODE,callback,begin=0x5c62cc,end=0x5c62cc)
        rng=random.Random(20261108182)
        for case in range(3000):
            count=2+case%2;order=rng.sample(range(count),count)
            r.uc.mem_write(indices,bytes(order));r.write(group+1,'<2B',count,1)
            bounds=(rng.randrange(65536),rng.randrange(65536));r.write(general+0x54,'<2H',*bounds)
            blobs=[]
            for i in range(count):
                report=bytearray(rng.randbytes(52))
                struct.pack_into('<2f',report,0,rng.uniform(-500,500),rng.uniform(-500,500))
                struct.pack_into('<H',report,0x22,rng.randrange(256))
                blobs.append(bytes(report))
            r.uc.mem_write(reports,b''.join(blobs))
            r.write(track+0x20,'<2f',rng.uniform(-500,500),rng.uniform(-500,500))
            expected=merged_report([blobs[i] for i in order],bounds)
            squared=squared_distance(bytes(r.uc.mem_read(track,0x1f0)),expected)
            captured.clear()
            self.assertEqual(r.call(0x5bfc0c,obj,group,indices,track,frame),1,case)
            self.assertEqual(captured,[(expected,squared,3)],case)
            self.assertEqual(bytes(r.uc.mem_read(reports,count*52)),b''.join(blobs),case)

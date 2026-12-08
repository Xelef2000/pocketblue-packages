import os
import random
import struct
import unittest
from touch_detection_store import DetectionStore
from touch_detector_reports import ReportProfile,DetectionReports,assemble_reports


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'),'private oracle not supplied')
class ReportsOracleTests(unittest.TestCase):
    def test_whole_report_assembly(self):
        from stock_runtime import StockRuntime
        r=StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        obj,cfg,output,heatptr,rowsptr=(r.alloc(n) for n in (0x19650,0xea0,4+48*52,288*156,256))
        r.write(obj+0x16608,'<Q',cfg);r.write(obj+0xca28,'<Q',rowsptr)
        r.write(r.symbol('g_EosTraceLoggingSeverity'),'<I',0)
        r.write(r.symbol('_ZGVZN25TouchProcessingSharedData8InstanceEvE8instance'),'<B',1)
        rng=random.Random(20261108133)
        profile=ReportProfile((30,42),(1.,)*256,tuple(range(42)),5,3,100,.1,.2,.1)
        r.write(obj+0x16524,'<2H',42,30);r.write(obj+0xc590,'<256f',*profile.signals);r.uc.mem_write(obj+0xc98c,bytes(profile.row_map))
        r.write(cfg+12,'<f',profile.match_threshold);r.write(cfg+0xe6c,'<2f',profile.threshold,profile.alternate_threshold)
        r.write(cfg+0xe74,'<H',profile.noise_delay);r.write(cfg+0xe5f,'<B',profile.history_delay);r.write(obj+0x19632,'<H',profile.terminal_age)
        profile=ReportProfile(profile.dimensions,profile.signals,profile.row_map,5,3,100,*r.read(cfg+0xe6c,'<2f'),r.read(cfg+12,'<f')[0])
        labels=bytes([1])*(288*156);parents=bytes(range(256));r.uc.mem_write(obj,labels);r.uc.mem_write(obj+0xf0fa,parents)
        for case in range(1500):
            store=DetectionStore();blobs=[]
            for i in range(48):
                blob=bytearray(0xb0);struct.pack_into('<4H',blob,0x30,1,1,4,4);struct.pack_into('<H',blob,0x38,16)
                blob[0x41]=1;blob[0x4c]=1;blob[0x4e]=rng.randrange(4)
                for j in range(9):struct.pack_into('<HHB',blob,0x50+j*6,1+j%3,1+j//3,int(j<blob[0x4e]))
                blobs.append(bytes(blob));record=bytearray(0x25c);status=rng.choice((0,0,1,1,2,3,4));ring=rng.randrange(10)
                struct.pack_into('<I',record,0x3c,status);record[0x259]=ring
                struct.pack_into('<2f',record,0,2.,2.);struct.pack_into('<f',record,0x18,2.)
                struct.pack_into('<4H',record,0x24,1,1,4,4);struct.pack_into('<5H',record,0x2c,rng.randrange(1,20),16,i,16,rng.randrange(6))
                record[0x36]=1;record[0x41]=rng.randrange(10);record[0x46]=rng.randrange(2)
                for j in range(10):
                    struct.pack_into('<6fIH',record,0x60+j*0x30,2.+j*.1,2.+j*.1,*(rng.choice((-300.,-100.,10.)) for _ in range(4)),rng.randrange(6),16)
                store.records[i]=bytes(record);store.active+=status in (1,2);store.allocated+=status!=0
            r.uc.mem_write(obj+0xca58,b''.join(blobs));r.uc.mem_write(obj+0xf3e0,b''.join(store.records));r.write(obj+0x16520,'<2B',store.active,store.allocated)
            initial=bytearray(rng.randbytes(4+48*52));initial[0]=rng.choice((0,0,0,1,10,33,34));reports=DetectionReports(initial);r.uc.mem_write(output,bytes(initial))
            heat=bytes([rng.choice((100,200))])*(288*156);rows=rng.randbytes(256);r.uc.mem_write(heatptr,heat);r.uc.mem_write(rowsptr,rows)
            noise=rng.randrange(200);source=rng.randrange(3);posture=rng.randrange(2)
            r.write(obj+0x16532,'<H',noise);r.write(obj+0xf3de,'<B',source);r.write(obj+0x16580,'<B',posture)
            assemble_reports(store,blobs,reports,profile=profile,heat=heat,labels=labels,parents=parents,rows=rows,noise=noise,source=source,posture=posture,palm_lookup=lambda record:False)
            r.call(0x5df8d0,obj,output,heatptr)
            actual=bytes(r.uc.mem_read(output,len(initial)));expected=bytes(reports.data)
            if actual!=expected:
                off=next(i for i,(a,b) in enumerate(zip(actual,expected)) if a!=b)
                self.fail(('reports',case,off,actual[off:off+16].hex(),expected[off:off+16].hex()))
            actual=bytes(r.uc.mem_read(obj+0xf3e0,48*0x25c));expected=b''.join(store.records)
            if actual!=expected:
                off=next(i for i,(a,b) in enumerate(zip(actual,expected)) if a!=b)
                self.fail(('tracks',case,off//0x25c,hex(off%0x25c),actual[off:off+16].hex(),expected[off:off+16].hex()))
            self.assertEqual(r.read(obj+0x16520,'<2B'),(store.active,store.allocated),case)

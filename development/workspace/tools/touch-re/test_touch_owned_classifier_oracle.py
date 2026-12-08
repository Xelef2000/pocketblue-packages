import importlib.util
import math
import os
from pathlib import Path
import random
import struct
from types import SimpleNamespace
import unittest
from touch_components import Component
from touch_owned_features import BlobFeatures
from touch_owned_classifier import classify_features


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'),'private oracle not supplied')
class OwnedClassifierOracleTests(unittest.TestCase):
    def test_whole_classifier_with_owned_features_and_nan_shape(self):
        from oracle_touch_classifier_profile import classifier_profile
        spec=importlib.util.spec_from_file_location('core',Path('/workspace/tools/touch-re/probe-core.py'))
        core=importlib.util.module_from_spec(spec);spec.loader.exec_module(core)
        r,base,_=core.initialize_core(os.environ['DUO2_STOCK_LIBRARY']);obj=base+2*0x19770
        profile=classifier_profile(r,obj);signals=r.read(obj+0xc590,'<256f')
        virtual=r.alloc(16);r.write(obj+0xc588,'<Q',virtual)
        rng=random.Random(20261108123)
        for case in range(2000):
            r.uc.mem_write(obj+0xca30,bytes(40));r.uc.mem_write(obj+0xca58,bytes(48*0xb0))
            palm,noise=case%2,(case//2)%2
            r.write(obj+0x16580,'<B',palm);r.write(obj+0x16534,'<B',noise)
            r.write(obj+0x19634,'<f',rng.uniform(-1.,1.))
            bias=r.read(obj+0x19634,'<f')[0]
            region=(case%3,5,25,5,35);r.write(virtual,'<5B',*region)
            blobs=[]
            for index in range(case%6):
                p=obj+0xca58+index*0xb0
                x,y=rng.randrange(25),rng.randrange(35)
                bounds=(x,y,x+rng.randrange(5),y+rng.randrange(7))
                count=rng.randrange(1,150);sample=rng.randrange(200)
                active=case%7!=0
                component=Component((0.,)*8,bounds,count,count,index,index+1 if active else 0,sample,1 if active else 4)
                r.write(p+0x24,'<2f',x+.5,y+.5)
                r.write(p+0x30,'<4H',*bounds);r.write(p+0x38,'<H',count)
                r.write(p+0x40,'<2B',component.state,component.label)
                r.write(p+0x48,'<4B',*(rng.randrange(2) for _ in range(4)))
                total=rng.randrange(5);kept=rng.randrange(total+1)
                r.write(p+0x4c,'<3B',sample,total,kept)
                r.write(p+0x8c,'<3f',math.nan if case%11==0 else rng.uniform(1,5),rng.uniform(0,5),rng.uniform(0,5))
                r.write(p+0x98,'<6B',*(rng.randrange(5) for _ in range(6)));r.write(p+0x9e,'<H',count)
                feature=BlobFeatures(component,position=r.read(p+0x24,'<2f'),flags=r.read(p+0x48,'<4B'),
                    peaks=[(0,0,0)]*total,active_peaks=kept,halo=r.read(p+0x94,'<f')[0],
                    shape=r.read(p+0x8c,'<2f'),topography=tuple(r.read(p+0x98+i*2,'<2B') for i in range(3)),area=count)
                blobs.append(feature)
            r.write(obj+0xf3de,'<B',sum(bool(f.component.label) for f in blobs))
            expected=classify_features(SimpleNamespace(blobs=blobs),signals=signals,profile=profile,
                height=42,high_noise=noise,palm_active=palm,bias=bias,virtual_region=region)
            self.assertEqual(r.call(0x5da890,obj),0,case)
            for blob in expected.blobs:
                self.assertEqual(bytes(r.uc.mem_read(obj+0xca58+blob.index*0xb0+0xa0,16)),struct.pack('<4f',*blob.scores),('scores',case,blob.index))
            self.assertEqual(r.read(obj+0xca30,'<6H'),expected.occupied_rows,('rows',case))
            self.assertEqual(r.read(obj+0xca56,'<2B'),(int(expected.occupied),)*2,('flags',case))

import math
import os
import random
import struct
import unittest
from touch_likelihood import quadratic_score


class LikelihoodNanTests(unittest.TestCase):
    def test_masked_and_unmasked_shape_nan(self):
        features=[0.]*10;features[7]=math.nan
        rows=[[1.]+[0.]*(9-i) for i in range(10)]
        self.assertTrue(math.isnan(quadratic_score(features,[0]*10,[0.]*10,rows,0.,2.,1.,3,4)))
        masks=[0]*10;masks[7]=1
        self.assertEqual(quadratic_score(features,masks,[0.]*10,rows,0.,2.,1.,3,4),3.)


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'),'private oracle not supplied')
class LikelihoodNanOracleTests(unittest.TestCase):
    def test_shape_nan_scores_against_whole_native(self):
        from stock_runtime import StockRuntime
        from reference_touch_likelihood_hook import calculate
        r=StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        obj,blob,cfg,features,masks=(r.alloc(n) for n in (0x19640,0xb0,0x900,40,10))
        r.write(obj+0x16608,'<Q',cfg)
        rng=random.Random(20261108122)
        for case in range(2000):
            r.write(cfg,'<576f',*(rng.uniform(-3.,3.) for _ in range(576)))
            r.write(cfg+0x870,'<4I',*(rng.randrange(10) for _ in range(4)))
            r.write(obj+0x16580,'<B',case%3)
            r.write(obj+0x19634,'<f',rng.uniform(-4.,4.))
            r.uc.mem_write(blob,rng.randbytes(0xb0));r.write(blob+0x38,'<H',case%10)
            values=[rng.uniform(-5.,5.) for _ in range(10)];values[7]=math.nan
            if case%3==0:values[8]=math.nan
            r.write(features,'<10f',*values)
            r.write(masks,'<10B',*(rng.choice((0,0,1,2)) for _ in range(10)))
            expected=bytearray(r.uc.mem_read(blob,0xb0))
            struct.pack_into('<4f',expected,0xa0,*calculate(r,obj,blob,features,masks))
            r.call(0x5dc604,obj,blob,features,masks)
            self.assertEqual(bytes(r.uc.mem_read(blob,0xb0)),expected,case)

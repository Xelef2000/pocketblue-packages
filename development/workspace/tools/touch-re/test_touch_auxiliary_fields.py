import os
import random
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'),'private oracle not supplied')
class AuxiliaryFieldsTests(unittest.TestCase):
    def test_whole_auxiliary_fields(self):
        from stock_runtime import StockRuntime
        from reference_touch_auxiliary_fields_hook import install_reference_touch_auxiliary_fields
        runtimes=[StockRuntime(os.environ['DUO2_STOCK_LIBRARY']) for _ in range(2)]
        for r in runtimes:
            obj,info,source=[r.alloc(n) for n in (128,0xf000,128)];r.write(r.symbol('g_EosTraceLoggingSeverity'),'<I',0)
        stats=install_reference_touch_auxiliary_fields(runtimes[1]);rng=random.Random(20261108119);a=runtimes[0]
        for case in range(4000):
            a.uc.mem_write(obj,rng.randbytes(a.heap-obj));a.write(obj+0x14,'<Q',info);a.write(source+2,'<H',rng.choice([0,4,8,65535]));a.write(source+8,'<B',rng.randrange(13))
            before=bytes(a.uc.mem_read(obj,a.heap-obj))
            for address in (0x33cd8c,0x33d330,0x33dc80,0x33e1fc,0x33ea34):
                returns=[]
                for r in runtimes:r.uc.mem_write(obj,before);returns.append(r.call(address,obj,source))
                self.assertEqual(returns[0],returns[1],(case,address));self.assertEqual(bytes(a.uc.mem_read(obj,a.heap-obj)),bytes(runtimes[1].uc.mem_read(obj,a.heap-obj)),(case,address))
        for key,value in stats.items():
            if key!='logging_fallback':self.assertGreater(value,0,key)


class PortableAuxiliaryTests(unittest.TestCase):
    def test_bounds_and_explicit_errors(self):
        import struct
        from touch_auxiliary import decode_auxiliary
        header=struct.pack('<BBHBBHI',0,0,8,0,3,65535,123456)
        self.assertEqual(decode_auxiliary(header).values,(3,65535,123456))
        for length in range(4):
            with self.assertRaises(ValueError):decode_auxiliary(header[:length])
        for length in range(4,12):
            with self.assertRaises(ValueError):decode_auxiliary(header[:length])
        self.assertEqual(decode_auxiliary(bytes([0,0,7,0])).error,0x80000029)
        self.assertEqual(decode_auxiliary(bytes([6,0,8,0])).error,0x80000030)
        with self.assertRaises(ValueError):decode_auxiliary(bytes([128,0,0,0]))
        scan=struct.pack('<BBHIB',50,0,8,10000,3)+bytes([2,4,6])
        self.assertEqual(decode_auxiliary(scan).values,(10000,(2,4,6)))
        with self.assertRaises(ValueError):decode_auxiliary(scan[:-1])
        self.assertEqual(decode_auxiliary(scan[:8]+bytes([11])).error,0x80000029)

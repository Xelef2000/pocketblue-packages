import os
import random
import struct
import unittest
from touch_components import ComponentScan


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
class ComponentScanOracleTests(unittest.TestCase):
    def test_owned_scan_against_native(self):
        from stock_runtime import StockRuntime
        from reference_touch_ccl_scan_hook import ENCODING_OFFSET, ENCODING_STEP
        from reference_touch_blob_moments_hook import STEP, FLOOR
        r = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        obj, inp, heat, labels, pairs, blobs, cfg, roots_ptr = (r.alloc(n) for n in
            (0x19640, 0x50, 288*16, 256, 128, 16*0xb0, 0x100, 256))
        r.write(obj+0x16608, '<Q', cfg)
        rng = random.Random(20261108118)
        vectors = ((-1,-1,0,1), (0,-1,-1,-1), (1,1,0,-1), (0,1,1,1))
        for case in range(3000):
            r.uc.mem_write(inp, bytes(0x50))
            r.write(inp, '<3Q', heat, labels, pairs)
            r.write(inp+0x20, '<Q', blobs)
            r.write(inp+0x18, '<Q', roots_ptr)
            r.uc.mem_write(roots_ptr,bytes(256))
            r.write(inp+0x28, '<f', rng.uniform(-.5, 1.2))
            bounds = (2, 2, rng.randrange(1, 12), rng.randrange(1, 12))
            r.write(inp+0x34, '<4H', *bounds)
            r.write(inp+0x3c, '<h', -1)
            capacity = rng.randrange(1, 65)
            r.write(inp+0x3e, '<H', capacity)
            visited = rng.randrange(65536)
            r.write(inp+0x42, '<H', visited)
            r.write(inp+0x46, '<H', 16)
            target, maximum, diagonals = rng.randrange(3), rng.randrange(1,17), rng.randrange(2)
            r.write(inp+0x4a, '<3B', target, maximum, diagonals)
            heat_bytes, parent_labels = rng.randbytes(288*16), rng.randbytes(288*16)
            roots = bytes(rng.randrange(3) for _ in range(256))
            r.uc.mem_write(heat, heat_bytes)
            r.uc.mem_write(obj, parent_labels)
            r.uc.mem_write(obj+0xf0fa, roots)
            r.uc.mem_write(labels, bytes(256))
            pair_before = rng.randbytes(128)
            r.uc.mem_write(pairs, pair_before)
            r.uc.mem_write(blobs, bytes(16*0xb0))
            r.write(obj+0xc590, '<256f', *(rng.uniform(-.5, 1.) for _ in range(256)))
            r.write(cfg+8, '<f', rng.choice((-.5, 0., .5, 1.)))
            r.write(obj+0xf3cb, '<16b', *(v for vector in vectors for v in vector))
            scan = ComponentScan(heat=heat_bytes, heat_stride=288, parent_labels=parent_labels,
                parent_roots=roots, label_width=16, label_height=16, origin=(0,0), bounds=bounds,
                target=target, baseline=r.read(inp+0x28,'<f')[0], signal_table=r.read(obj+0xc590,'<256f'),
                threshold=r.read(cfg+8,'<f')[0], encoding_offset=ENCODING_OFFSET,
                encoding_step=ENCODING_STEP, moment_step=STEP, moment_floor=FLOOR,
                diagonals=bool(diagonals), vectors=vectors, max_blobs=maximum, pair_capacity=capacity, visited=visited)
            expected_return = scan.run()
            returned = r.call(0x5db5cc, obj, inp)
            self.assertEqual(returned, expected_return, ('return',case))
            self.assertEqual(bytes(r.uc.mem_read(labels,256)), scan.labels, ('labels',case))
            self.assertEqual(r.read(inp+0x3c,'<h')[0],scan.last_index,('index',case))
            self.assertEqual(r.read(inp+0x48,'<B')[0],scan.last_label,('label',case))
            self.assertEqual(r.read(inp+0x42,'<H')[0],scan.visited,('visited',case))
            self.assertEqual(r.read(inp+0x40,'<H')[0],scan.pair_count,('pair count',case))
            expected_pairs = bytearray(pair_before)
            for index,pair in enumerate(scan.pairs):struct.pack_into('<2B',expected_pairs,index*2,*pair)
            self.assertEqual(bytes(r.uc.mem_read(pairs,128)),expected_pairs,('pairs',case))
            expected_blobs = bytearray(16*0xb0)
            for index,blob in enumerate(scan.components):
                p=index*0xb0
                struct.pack_into('<8f',expected_blobs,p,*blob.moments)
                struct.pack_into('<4H3H',expected_blobs,p+0x30,*blob.bounds,blob.count,blob.max_count,blob.index)
                struct.pack_into('<4B',expected_blobs,p+0x40,4,blob.label,blob.label,0)
                struct.pack_into('<B',expected_blobs,p+0x4c,blob.minimum)
            self.assertEqual(bytes(r.uc.mem_read(blobs,len(expected_blobs))),expected_blobs,('blobs',case))
            self.assertEqual(r.read(obj+0xf3cb,'<16b'),tuple(v for vector in scan.vectors for v in vector),('vectors',case))

            if returned == 0:
                threshold = rng.choice((-.5, 0., .5, 1.))
                maximum_cells = rng.randrange(65536)
                r.write(cfg+0xc, '<f', threshold)
                r.write(inp+0x44, '<H', maximum_cells)
                scan.finalize(signal_threshold=threshold, maximum_cells=maximum_cells)
                self.assertEqual(r.call(0x5db720,obj,inp),0,('finalize return',case))
                self.assertEqual(bytes(r.uc.mem_read(roots_ptr,256)),scan.roots,('roots',case))
                self.assertEqual(r.read(inp+0x40,'<H')[0],0,('cleared pair count',case))
                self.assertEqual(r.read(inp+0x49,'<B')[0],scan.active_count,('active',case))
                self.assertEqual(r.read(inp+0x44,'<H')[0],scan.maximum_cells,('maximum',case))
                for index,blob in enumerate(scan.components):
                    p=index*0xb0
                    struct.pack_into('<8f',expected_blobs,p,*blob.moments)
                    struct.pack_into('<4H3H',expected_blobs,p+0x30,*blob.bounds,blob.count,blob.max_count,blob.index)
                    struct.pack_into('<4B',expected_blobs,p+0x40,blob.state,blob.label,index+1,0)
                    struct.pack_into('<B',expected_blobs,p+0x4c,blob.minimum)
                self.assertEqual(bytes(r.uc.mem_read(blobs,len(expected_blobs))),expected_blobs,('final blobs',case))

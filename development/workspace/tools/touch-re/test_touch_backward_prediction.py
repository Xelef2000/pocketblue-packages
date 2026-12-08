import os
import random
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
class BackwardPredictionOracleTests(unittest.TestCase):
    def test_complete_function_and_deque_memory(self):
        from stock_runtime import StockRuntime
        from reference_touch_backward_prediction_hook import install_reference_touch_backward_prediction
        native = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        reference = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        stats = install_reference_touch_backward_prediction(reference)
        rng = random.Random(2026110813)
        allocations = []
        for r in (native, reference):
            allocations.append([r.alloc(n) for n in (0x200, 32, 4096, 4096, 4096)])
        self.assertEqual(*allocations)
        obj, mapping, *blocks = allocations[0]
        base_heap = native.heap
        for i in range(4000):
            start = rng.choice([0, 1, 510, 511, 512, 1022, 1023, rng.randrange(1024)])
            count = rng.choice([0, 1, 2, 30, 1535-start])
            phase = rng.choice([0, 1, 2, 255])
            status = rng.choice([0, 1, 2, 3, 5])
            map_capacity = rng.choice([3, 4])
            object_bytes = rng.randbytes(0x200)
            payloads = [rng.randbytes(4096) for _ in blocks]
            for r in (native, reference):
                r.heap = base_heap
                r.uc.mem_write(obj, object_bytes)
                r.write(obj+0xd4, '<I', status)
                r.write(obj+0x10f, '<B', phase)
                r.write(obj+0x110, '<6Q', mapping, mapping, mapping+24,
                        mapping+map_capacity*8, start, count)
                r.write(mapping, '<4Q', *blocks, 0)
                for block, payload in zip(blocks, payloads):
                    r.uc.mem_write(block, payload)
                r.call(0x5cad64, obj)
            self.assertEqual(native.heap, reference.heap, i)
            # Includes complete track object, map, old/new block bytes and allocations.
            self.assertEqual(bytes(native.uc.mem_read(obj, native.heap-obj)),
                             bytes(reference.uc.mem_read(obj, reference.heap-obj)),
                             (i, start, count, phase, status, map_capacity))
        for key in ('empty', 'append', 'pop', 'growth', 'reclaim', 'finished'):
            self.assertGreater(stats[key], 0, key)
        self.assertEqual(stats['calls'], 4000)

    def test_repeated_consumption_to_empty(self):
        from stock_runtime import StockRuntime
        from reference_touch_backward_prediction_hook import install_reference_touch_backward_prediction
        runtimes = [StockRuntime(os.environ['DUO2_STOCK_LIBRARY']) for _ in range(2)]
        stats = install_reference_touch_backward_prediction(runtimes[1])
        for r in runtimes:
            obj, mapping, block = [r.alloc(n) for n in (0x200, 8, 4096)]
            r.write(mapping, '<Q', block)
            r.write(block, '<20Q', *range(20))
            r.write(obj+0x110, '<6Q', mapping, mapping, mapping+8, mapping+8, 0, 20)
            r.write(obj+0xd4, '<I', 2)
        for step in range(45):
            for r in runtimes:
                r.write(obj+8, '<Q', 1000+step)
                r.call(0x5cad64, obj)
            self.assertEqual(bytes(runtimes[0].uc.mem_read(obj, runtimes[0].heap-obj)),
                             bytes(runtimes[1].uc.mem_read(obj, runtimes[1].heap-obj)), step)
        self.assertEqual(runtimes[1].read(obj+0x138, '<Q')[0], 0)
        self.assertEqual(runtimes[1].read(obj+0x10d, '<B')[0], 3)
        self.assertGreater(stats['empty'], 0)

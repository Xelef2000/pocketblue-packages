import os
import random
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
class HistoryPreparationOracleTests(unittest.TestCase):
    queue_replacement = False
    queue_only = False

    def test_complete_preparation_with_independent_helpers(self):
        from stock_runtime import StockRuntime
        from reference_touch_backward_gates_hook import install_reference_touch_backward_gates
        from reference_touch_history_line_hook import install_reference_touch_history_line
        from reference_touch_history_preparation_hook import install_reference_touch_history_preparation
        runtimes = [StockRuntime(os.environ['DUO2_STOCK_LIBRARY']) for _ in range(2)]
        gates = install_reference_touch_backward_gates(runtimes[1]) if not self.queue_only else None
        lines = install_reference_touch_history_line(runtimes[1]) if not self.queue_only else None
        stats = install_reference_touch_history_preparation(runtimes[1]) if not self.queue_only else None
        if self.queue_replacement:
            from reference_touch_history_queue_hook import install_reference_touch_history_queue
            queue_stats = install_reference_touch_history_queue(runtimes[1])
        for r in runtimes:
            obj, cfg, jitter, frame, bounds, managers, manager, mapping, block = [r.alloc(n) for n in (0x200, 64, 64, 16, 64, 8, 0x3400, 16, 4096)]
            r.write(0xd2e3f0, '<Q', cfg)
            r.write(0xd2e3d8, '<Q', jitter)
            r.write(0xd2e270, '<Q', managers)
            r.write(managers, '<Q', manager)
            r.write(bounds+0x18, '<2f', 100., 200.)
            r.write(jitter+0x1c, '<2f', .1, .1)
        base_heap = runtimes[0].heap
        rng = random.Random(2026110818)
        for i in range(6000):
            data, payload = rng.randbytes(0x200), rng.randbytes(4096)
            mode = rng.choice([0, 0, 1, 2, 3, 255])
            previous = [rng.choice([0., 1., 5., 50., 99., 100.]), rng.choice([0., 1., 5., 100., 199., 200.])]
            older = [rng.uniform(0, 100), rng.uniform(0, 200)]
            if i % 10 == 0:
                older = previous[:]
            current = [rng.choice([0., 1., 100., rng.uniform(0, 100)]), rng.choice([0., 1., 200., rng.uniform(0, 200)])]
            source, frame_flag, mask = rng.randrange(3), rng.randrange(3), rng.randrange(16)
            length, capacity = rng.choice([0, 1, 509, 510, 511]), rng.choice([1, 2])
            pending, blocked, special, extra = [rng.randrange(3) for _ in range(4)]
            irregular = rng.choice([0, 1, 2, 255])
            for r in runtimes:
                r.heap = base_heap
                r.uc.mem_write(obj, data)
                r.uc.mem_write(block, payload)
                r.write(mapping, '<2Q', block, 0)
                r.write(obj+0x110, '<6Q', mapping, mapping, mapping+8, mapping+capacity*8, 0, length)
                r.write(obj+0x1a0, '<Q', bounds)
                r.write(obj+0x198, '<I', 0)
                r.write(obj+0x10d, '<2B', mode, mask)
                for off, value in ((0x141, pending), (0x142, blocked), (0x157, special), (0x1c1, extra)):
                    r.write(obj+off, '<B', value)
                r.write(obj+0x28, '<2f', *previous)
                r.write(obj+0x30, '<2f', *older)
                r.write(obj+0x38, '<2f', *current)
                r.write(frame, '<4B', source, 0, 0, frame_flag)
                r.write(manager+0x488+0x2eaf, '<B', irregular)
                r.write(cfg+4, '<3f', 2., 4., 8.)
                r.write(cfg+0x14, '<2f', .5, 2.)
                r.write(cfg+0x20, '<f', .2)
                r.call(0x5c89dc, obj, frame)
            self.assertEqual(runtimes[0].heap, runtimes[1].heap, i)
            self.assertEqual(bytes(runtimes[0].uc.mem_read(obj, runtimes[0].heap-obj)),
                             bytes(runtimes[1].uc.mem_read(obj, runtimes[1].heap-obj)),
                             (i, mode, previous, older, current, mask))
        if not self.queue_only:
            self.assertEqual(set(stats['routes']), {'finished', 'direction', 'threshold', 'seed'})
            self.assertEqual(set(stats['interpolation_counts']), {-1, 0, 1, 2})
            self.assertGreater(stats['interpolation_growth'], 0)
            self.assertEqual(set(gates['directions']), {0, 1, 2, 4, 8})
            self.assertGreater(lines['border_calls'], 0)
        if self.queue_replacement:
            for key, count in queue_stats.items():
                self.assertGreater(count, 0, key)

    def test_interpolation_queue_with_native_growth(self):
        from stock_runtime import StockRuntime
        from reference_touch_history_preparation_hook import install_reference_touch_history_preparation
        runtimes = [StockRuntime(os.environ['DUO2_STOCK_LIBRARY']) for _ in range(2)]
        stats = install_reference_touch_history_preparation(runtimes[1]) if not self.queue_only else None
        if self.queue_replacement:
            from reference_touch_history_queue_hook import install_reference_touch_history_queue
            queue_stats = install_reference_touch_history_queue(runtimes[1])
        for r in runtimes:
            line, queue, mapping, block = [r.alloc(n) for n in (64, 48, 16, 4096)]
        base_heap = runtimes[0].heap
        rng = random.Random(2026110819)
        for i in range(2000):
            count = rng.choice([-1, 0, 1, 2, 3, 10])
            first, last = [[rng.uniform(-200, 200) for _ in range(2)] for _ in range(2)]
            length = rng.choice([0, 1, 510, 511])
            for r in runtimes:
                r.heap = base_heap
                r.write(line+0x20, '<4f', *first, *last)
                r.write(queue, '<6Q', mapping, mapping, mapping+8, mapping+16, 0, length)
                r.write(mapping, '<2Q', block, 0)
                r.uc.mem_write(block, bytes(4096))
                r.call(0x69d7fc, line, queue, count & 0xffffffff)
            self.assertEqual(runtimes[0].heap, runtimes[1].heap, i)
            self.assertEqual(bytes(runtimes[0].uc.mem_read(line, runtimes[0].heap-line)),
                             bytes(runtimes[1].uc.mem_read(line, runtimes[1].heap-line)), i)
        if self.queue_replacement:
            self.assertGreater(queue_stats['interpolation'], 0)
        if not self.queue_only:
            self.assertEqual(stats['interpolation_calls'], 2000)
            self.assertGreater(stats['interpolation_growth'], 0)

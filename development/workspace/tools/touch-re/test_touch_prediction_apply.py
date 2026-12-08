import os
import random
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
class PredictionApplyOracleTests(unittest.TestCase):
    def test_complete_function_and_backwards_integration(self):
        from stock_runtime import StockRuntime
        from reference_touch_prediction_apply_hook import install_reference_touch_prediction_apply
        from reference_touch_backward_prediction_hook import install_reference_touch_backward_prediction
        runtimes = [StockRuntime(os.environ['DUO2_STOCK_LIBRARY']) for _ in range(2)]
        stats = install_reference_touch_prediction_apply(runtimes[1])
        backward = install_reference_touch_backward_prediction(runtimes[1])
        rng = random.Random(2026110814)
        for r in runtimes:
            obj, cfg, bounds, region, out, mapping, block = [r.alloc(n) for n in (0x200, 0x40, 0x40, 16, 16, 8, 4096)]
            r.write(0xd2e3f0, '<Q', cfg)
            r.write(0xd2a110, '<B', 1)
            r.write(bounds+0x18, '<2f', 100., 200.)
            r.write(mapping, '<Q', block)
        for i in range(12000):
            data = rng.randbytes(0x200)
            payload = rng.randbytes(4096)
            status = rng.choice([0, 1, 2, 3, 5, 0xffffffff])
            mode, blocked, held, pending = [rng.choice([0, 1, 2, 255]) for _ in range(4)]
            source, previous, source_flag = rng.randrange(3), rng.randrange(3), rng.randrange(4)
            virtual = rng.choice([None, (0, 0, 20, 0, 20), (1, 0, 20, 0, 20)])
            grid = rng.choice([(0., 0.), (20., 20.), (21., 20.), (10., 10.)])
            positions = [[rng.choice([0., -0., -2., 1., 100., 200., rng.uniform(-30, 230)]) for _ in range(2)] for _ in range(4)]
            margin, movement = rng.choice([0., 1., 5., 50., 150.]), rng.choice([0., 1., 2., 10.])
            rectangle = (0., 0., rng.choice([0., 7.999, 8., 20.]), rng.choice([0., 7.999, 8., 20.]))
            count = rng.choice([0, 1, 2, 20])
            phase = rng.choice([0, 1, 2, 255])
            for r in runtimes:
                r.uc.mem_write(obj, data)
                r.uc.mem_write(block, payload)
                r.write(out, '<2Q', 0xffffffffffffffff, 0x123456789abcdef0)
                r.write(0xd2a100, '<I', previous)
                r.write(obj+0x1a0, '<Q', bounds)
                r.write(obj+0x1b8, '<Q', region if virtual else 0)
                if virtual:
                    r.write(region, '<5B', *virtual)
                r.write(cfg+0x24, '<2f', margin, movement)
                r.write(obj+0xd4, '<I', status)
                for off, value in ((0x10d, mode), (0x154, blocked), (0x148, held), (0xd8, pending), (0x10f, phase)):
                    r.write(obj+off, '<B', value)
                r.write(obj+0x14c, '<I', source_flag)
                r.write(obj+0x110, '<6Q', mapping, mapping, mapping+8, mapping+8, 0, count)
                for off, pair in zip((0, 0x20, 0x28, 0x38), positions):
                    r.write(obj+off, '<2f', *pair)
                r.write(obj+0x40, '<2f', *grid)
                r.write(obj+0x1d8, '<4f', *rectangle)
                r.call(0x5caa9c, obj, out, source)
            self.assertEqual(bytes(runtimes[0].uc.mem_read(obj, runtimes[0].heap-obj)),
                             bytes(runtimes[1].uc.mem_read(obj, runtimes[1].heap-obj)),
                             (i, status, mode, blocked, held, pending, virtual))
        self.assertEqual(set(stats['routes']), {'idle', 'backward', 'virtual', 'forward'})
        for key in ('accepted', 'status_changes', 'rejected', 'virtual_holds', 'pending_holds'):
            self.assertGreater(stats[key], 0, key)
        for key in ('empty', 'append', 'pop'):
            self.assertGreater(backward[key], 0, key)

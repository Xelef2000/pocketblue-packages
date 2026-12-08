import os
import random
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
class ForwardPredictionOracleTests(unittest.TestCase):
    def test_decision_and_output_writes(self):
        from stock_runtime import StockRuntime
        from reference_touch_forward_prediction_hook import calculate
        r = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        rng = random.Random(2026110812)
        obj, cfg, bounds, out = [r.alloc(n) for n in (0x200, 0x40, 0x40, 16)]
        r.write(0xd2e3f0, '<Q', cfg)
        seen, decisions = set(), set()
        rejected_writes = 0
        for i in range(14000):
            r.uc.mem_write(obj, rng.randbytes(0x200))
            r.write(obj+0x1a0, '<Q', bounds)
            r.write(bounds+0x18, '<2f', 100., 200.)
            r.write(cfg+0x24, '<2f', rng.choice([0., 1., 5., 50., 150.]), rng.choice([0., 1., 2., 10.]))
            r.write(obj+0xd4, '<I', rng.randrange(6))
            for off in (0, 0x20, 0x28, 0x38):
                r.write(obj+off, '<2f', *[rng.choice([0., -0., -2., 1., 100., 200., rng.uniform(-30, 230)]) for _ in range(2)])
            r.write(obj+0x1d8, '<4f', 0., 0., rng.choice([0., 7.999, 8., 20.]), rng.choice([0., 7.999, 8., 20.]))
            r.write(out, '<4f', 123., -456., 789., -123.)
            before = bytes(r.uc.mem_read(obj, 0x200))
            output_before = bytes(r.uc.mem_read(out, 16))
            source = rng.randrange(3)
            accepted, branches = calculate(r, obj, out, source)
            expected = bytes(r.uc.mem_read(out, 16))
            seen.update(branches); decisions.add(accepted)
            rejected_writes += not accepted and expected != output_before
            r.uc.mem_write(out, output_before)
            result = r.call(0x5ca2bc, obj, out, source)
            self.assertEqual(bool(result & 255), accepted, i)
            self.assertEqual(bytes(r.uc.mem_read(out, 16)), expected, i)
            self.assertEqual(bytes(r.uc.mem_read(obj, 0x200)), before, i)
        self.assertEqual(seen, {'interior', 'small-history', 'left', 'right', 'top', 'bottom', 'rejected'})
        self.assertEqual(decisions, {False, True})
        self.assertGreater(rejected_writes, 0)

import os
import random
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
class AssignmentCostOracleTests(unittest.TestCase):
    def test_complete_matrix_initialization(self):
        from stock_runtime import StockRuntime
        from reference_touch_assignment_cost_hook import initialize_costs
        r = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        obj, inputs, tracks, detections, costs, marks = [r.alloc(n) for n in (32, 112, 64, 64, 528, 272)]
        rng = random.Random(2026110820)
        seen = set()
        for i in range(6000):
            r.uc.mem_write(obj, rng.randbytes(32))
            r.uc.mem_write(inputs, rng.randbytes(112))
            r.uc.mem_write(costs, rng.randbytes(528))
            r.uc.mem_write(marks, rng.randbytes(272))
            nt, nd = rng.randrange(17), rng.randrange(17)
            seen.add((nt == 0, nd == 0, nt > nd, nt < nd))
            r.write(inputs, '<4Q', tracks, detections, costs, marks)
            r.write(inputs+0x60, '<2BH', nt, nd, rng.choice([0, 1, 25, 100, 10000, 65535]))
            for ptr in (tracks, detections):
                r.write(ptr, '<32H', *[rng.choice([0, 1, 5, 10, 100, 65535, rng.randrange(65536)]) for _ in range(32)])
            before = bytes(r.uc.mem_read(obj, r.heap-obj))
            initialize_costs(r, obj, inputs)
            expected = bytes(r.uc.mem_read(obj, r.heap-obj))
            r.uc.mem_write(obj, before)
            r.call(0x5be8f4, obj, inputs)
            self.assertEqual(bytes(r.uc.mem_read(obj, r.heap-obj)), expected, (i, nt, nd))
        self.assertIn((True, True, False, False), seen)
        self.assertTrue(any(row[2] for row in seen))
        self.assertTrue(any(row[3] for row in seen))

    def test_quantization_blocks_and_live_indices(self):
        from stock_runtime import StockRuntime
        from reference_touch_assignment_cost_hook import quantize_block
        from reference_touch_velocity_hook import put_float
        from unicorn import arm64_const as arm
        r = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        inputs, tracks, detected, source = [r.alloc(n) for n in (112, 64, 64, 16)]
        r.write(inputs, '<2Q', tracks, detected)
        rng = random.Random(2026110821)
        for i in range(6000):
            for is_detected, address, stop, off_reg, idx_reg in (
                    (False, 0x5be820, 0x5be850, arm.UC_ARM64_REG_X26, arm.UC_ARM64_REG_X27),
                    (True, 0x5be87c, 0x5be8ac, arm.UC_ARM64_REG_X24, arm.UC_ARM64_REG_X25)):
                r.write(source, '<2f', *[rng.choice([0., -0., -.5, .5, -1.5, 65535.5, -1e10, 1e10, rng.uniform(-65536, 65536)]) for _ in range(2)])
                r.uc.mem_write(tracks, rng.randbytes(64))
                r.uc.mem_write(detected, rng.randbytes(64))
                offset, index = rng.randrange(16)*4, rng.randrange(16)
                before = bytes(r.uc.mem_read(inputs, r.heap-inputs))
                quantize_block(r, source, inputs, offset, is_detected)
                expected = bytes(r.uc.mem_read(inputs, r.heap-inputs))
                r.uc.mem_write(inputs, before)
                r.uc.reg_write(arm.UC_ARM64_REG_X19, inputs)
                r.uc.reg_write(off_reg, offset)
                r.uc.reg_write(idx_reg, index)
                put_float(r.uc, arm.UC_ARM64_REG_S8, .5)
                r.call(address, source, stop_at=stop)
                self.assertEqual(bytes(r.uc.mem_read(inputs, r.heap-inputs)), expected, (i, is_detected))
                self.assertEqual(r.uc.reg_read(idx_reg), index+1)

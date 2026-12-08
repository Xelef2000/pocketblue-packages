import math
import os
import random
import unittest

from pen_decision_program import DecisionProgram, double_bits
from pen_decision_graph import as_double


class DecisionProgramTests(unittest.TestCase):
    def test_ordered_addition(self):
        program = DecisionProgram([
            ('literal', 'a', double_bits(1.e16)), ('literal', 'b', double_bits(-1.e16)),
            ('sum', 'c', 'a', 'b'), ('literal', 'd', double_bits(1.)),
            ('sum', 'c', 'c', 'd'), ('return', 'c')], {})
        self.assertEqual(program.evaluate_bits([0]*25), double_bits(1.))

    def test_bounds_and_unproved_memory(self):
        for operations in ([('jump', 99)], [('lookup', 'a', 'zero', None, 0, 8, False)],
                           [('unknown',)], [('jump', 0)]):
            with self.assertRaises(ValueError):
                DecisionProgram(operations, {}).evaluate_bits([0]*25)

    @unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
    def test_all_supported_models(self):
        from extract_pen_decision_program import SUPPORTED
        self.check_models(SUPPORTED)

    @unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
    def test_delta_models(self):
        from extract_pen_decision_program import DELTA_SUPPORTED
        self.check_models(DELTA_SUPPORTED)

    @unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
    def test_delta_callee_state_independence(self):
        from extract_pen_decision_program import DELTA_SUPPORTED, extract_program
        from stock_runtime import StockRuntime
        from unicorn import arm64_const as arm
        r = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        features = r.alloc(200)
        rng = random.Random(0x20261030)
        for address in DELTA_SUPPORTED:
            program, _ = extract_program(r, address)
            for _ in range(20):
                vector = [double_bits(rng.uniform(-10, 10)) for _ in range(25)]
                registers = {getattr(arm, f'UC_ARM64_REG_X{i}'): rng.getrandbits(64)
                             for i in range(19, 30)}
                for reg, value in registers.items():
                    r.uc.reg_write(reg, value)
                r.write(features, '<25Q', *vector)
                r.call(address, features)
                self.assertEqual(program.evaluate_bits(vector), r.uc.reg_read(arm.UC_ARM64_REG_D0))
                for reg, value in registers.items():
                    self.assertEqual(r.uc.reg_read(reg), value)

    def check_models(self, addresses):
        from extract_pen_decision_program import extract_program
        from stock_runtime import StockRuntime
        from unicorn import arm64_const as arm
        r = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        features = r.alloc(200)
        for address in addresses:
            with self.subTest(address=hex(address)):
                program, _ = extract_program(r, address)
                rng = random.Random(address)
                # Every model constant plus adjacent doubles supplies threshold
                # cases without publishing or assuming which constants are splits.
                pool = {0, double_bits(-0.), double_bits(1.), double_bits(-1.),
                        double_bits(math.inf), double_bits(-math.inf), double_bits(math.nan),
                        0xffffffff, 0x3ff00000ffffffff, 0x7ff80000ffffffff,
                        0xfff8000000000000, 0x7ff0000000000001}
                for value in program.constants.values():
                    f = as_double(value)
                    pool.update((value, double_bits(math.nextafter(f, -math.inf)),
                                 double_bits(math.nextafter(f, math.inf))))
                pool = sorted(pool)
                vectors = [[value]*25 for value in pool]
                vectors += [[rng.getrandbits(64) for _ in range(25)] for _ in range(500)]
                vectors += [[rng.choice(pool) for _ in range(25)] for _ in range(1000)]
                for case, vector in enumerate(vectors):
                    r.write(features, '<25Q', *vector)
                    r.call(address, features)
                    self.assertEqual(program.evaluate_bits(vector),
                                     r.uc.reg_read(arm.UC_ARM64_REG_D0), case)
                    self.assertEqual(r.read(features, '<25Q'), tuple(vector))

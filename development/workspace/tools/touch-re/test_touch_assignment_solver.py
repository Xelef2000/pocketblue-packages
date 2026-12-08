import itertools
import os
import random
import unittest
from touch_assignment_solver import solve_assignment


class AssignmentOptimalityTests(unittest.TestCase):
    def test_small_matrices_against_exhaustive_optimum(self):
        rng = random.Random(2026110822)
        for n in range(1, 7):
            for _ in range(80):
                matrix = [[rng.randrange(5) for _ in range(n)] for _ in range(n)]
                result = solve_assignment(matrix)
                self.assertEqual(sorted(result['match']), list(range(n)))
                value = sum(matrix[i][j] for i, j in enumerate(result['match']))
                optimum = min(sum(matrix[i][j] for i, j in enumerate(p)) for p in itertools.permutations(range(n)))
                self.assertEqual(value, optimum)


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
class AssignmentSolverOracleTests(unittest.TestCase):
    def test_full_solver_workspace_and_tie_order(self):
        from stock_runtime import StockRuntime
        from reference_touch_assignment_solver_hook import calculate
        r = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        obj, inputs, costs, marks = [r.alloc(n) for n in (32, 112, 4700, 2400)]
        workspace = [r.alloc(112) for _ in range(8)]
        rng = random.Random(2026110823)
        augmented = 0
        for i in range(5000):
            n = rng.choice([0, 1, 2, 3, 4, 8, 12, 16, 17, 24, 32, 33, 40, 47, 48])
            stride = n
            r.uc.mem_write(obj, rng.randbytes(r.heap-obj))
            r.write(obj, '<3B', n, n, stride)
            r.write(obj+8, '<2Q', marks, costs)
            r.write(inputs+0x20, '<8Q', *workspace)
            mode = i % 4
            matrix = [[rng.randrange(1001) if mode == 0 else rng.choice([0, 1, 2, 100, 1000]) if mode == 1 else 100 if mode == 2 else ((row+col) % 3) for col in range(n)] for row in range(n)]
            if n:
                r.write(costs, '<'+str(n*n)+'H', *sum(matrix, []))
            before = bytes(r.uc.mem_read(obj, r.heap-obj))
            _, count = calculate(r, obj, inputs)
            augmented += count
            expected = bytes(r.uc.mem_read(obj, r.heap-obj))
            r.uc.mem_write(obj, before)
            r.call(0x5bea24, obj, inputs)
            actual = bytes(r.uc.mem_read(obj, r.heap-obj))
            if actual != expected:
                off = next(k for k,(a,b) in enumerate(zip(actual,expected)) if a != b)
                self.fail((i, n, mode, hex(obj+off), actual[off:off+16].hex(), expected[off:off+16].hex(), matrix))
        self.assertGreater(augmented, 0)

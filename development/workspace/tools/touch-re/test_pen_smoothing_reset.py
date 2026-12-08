import os
import random
import unittest


@unittest.skipUnless(
    os.environ.get("DUO2_STOCK_LIBRARY"), "private oracle not supplied"
)
class SmoothingResetOracleTests(unittest.TestCase):
    def test_retained_scalar_and_matrix_bytes(self):
        from stock_runtime import StockRuntime
        from reference_pen_smoothing_reset_hook import (
            initialize_kalman,
            run_smoothing_reset,
        )
        from pen_smoothing_reset import initial_matrices

        r = StockRuntime(os.environ["DUO2_STOCK_LIBRARY"])
        obj = r.alloc(0x250)
        r.call(0x649AA4, obj)
        original = bytes(r.uc.mem_read(obj, 0x250))
        regions = [(obj, 0x250)]
        pointer_offsets = [0xC0 + off for off in initial_matrices()] + [0x1B0, 0x1C0]
        for off in initial_matrices():
            ptr, rows, cols = r.read(obj + 0xC0 + off, "<3Q")
            regions.append((ptr, rows * cols * 8))
        for off in (0x1B0, 0x1C0):
            regions.append((r.read(obj + off, "<Q")[0], 32))
        rng = random.Random(2026110932)
        for case in range(5000):
            for a, n in regions:
                r.uc.mem_write(a, rng.randbytes(n))
            # Preserve only the matrix/vector ABI, randomizing every scalar.
            for off in pointer_offsets:
                size = 16 if off in (0x1B0, 0x1C0) else 24
                r.uc.mem_write(obj + off, original[off : off + size])
            before = [bytes(r.uc.mem_read(a, n)) for a, n in regions]
            (initialize_kalman if case % 2 else run_smoothing_reset)(r, obj)
            expected = [bytes(r.uc.mem_read(a, n)) for a, n in regions]
            for (a, n), data in zip(regions, before):
                r.uc.mem_write(a, data)
            r.call(0x649AA4 if case % 2 else 0x649ED4, obj)
            for region, ((a, n), data) in enumerate(zip(regions, expected)):
                actual = bytes(r.uc.mem_read(a, n))
                self.assertEqual(
                    actual,
                    data,
                    (
                        case,
                        region,
                        [
                            (hex(i), x, y)
                            for i, (x, y) in enumerate(zip(actual, data))
                            if x != y
                        ][:20],
                    ),
                )

import os
import random
import unittest
from pen_angle_smoothing import AngleSmoother


class AngleTests(unittest.TestCase):
    def test_missing_hold_then_expire(self):
        s = AngleSmoother()
        self.assertEqual(s.update(9000, 2, 10), 9000)
        for _ in range(80):
            self.assertEqual(s.update(65535, 2, 10), 9000)
        self.assertEqual(s.update(65535, 2, 10), 65535)

    def test_wrap(self):
        s = AngleSmoother()
        s.update(35990, 2, 0)
        self.assertGreater(s.update(10, 2, 0), 35000)


@unittest.skipUnless(
    os.environ.get("DUO2_STOCK_LIBRARY"), "private stock library not supplied"
)
class StockAngleTests(unittest.TestCase):
    def test_differential_sequences(self):
        from stock_runtime import StockRuntime

        r = StockRuntime(os.environ["DUO2_STOCK_LIBRARY"])
        smoother, value_ptr, memory, string = (r.alloc(n) for n in (0x400, 2, 0x30, 32))
        r.write(memory + 8, "<d", 65535.0)
        r.write(memory + 0x28, "<H", 65535)
        s = AngleSmoother()
        rng = random.Random(31017)
        for i in range(6000):
            state = rng.randrange(6) if i % 300 < 200 else 2
            value = (
                65535
                if i % 300 >= 200
                else rng.choice((0, 1, 35999, 65535, rng.randrange(36000)))
            )
            threshold = rng.choice((0, 1, 10, 100, 1000))
            r.write(value_ptr, "<H", value)
            r.call(0x64A6EC, smoother, value_ptr, memory, string, state, threshold)
            expected = s.update(value, state, threshold)
            self.assertEqual(r.read(value_ptr, "<H")[0], expected, i)
            self.assertEqual(r.read(memory, "<H")[0], s.remaining, i)
            self.assertEqual(r.read(memory + 8, "<d")[0], s.previous_unwrapped, i)
            self.assertEqual(r.read(memory + 0x28, "<H")[0], s.previous_output, i)
            begin, end = r.read(memory + 0x10, "<QQ")
            self.assertEqual((end - begin) // 16, len(s.history), i)
            self.assertEqual(
                [r.read(p, "<d")[0] for p in range(begin, end, 16)],
                sorted(s.history),
                i,
            )

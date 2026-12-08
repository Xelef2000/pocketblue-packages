import os
import random
import unittest


@unittest.skipUnless(
    os.environ.get("DUO2_STOCK_LIBRARY"), "private oracle not supplied"
)
class OuterPostGateOracleTests(unittest.TestCase):
    def test_nonanalog_gates(self):
        from stock_runtime import StockRuntime
        from reference_pen_outer_post_hook import make_outer_post

        r = StockRuntime(os.environ["DUO2_STOCK_LIBRARY"])
        run, reset, stats = make_outer_post(r)
        obj, source, output = [r.alloc(n) for n in (0x1708, 0x180, 0x220)]
        regions = [(obj, 0x1708), (source, 0x180), (output, 0x220)]
        rng = random.Random(2026110936)
        for case in range(10000):
            for a, n in regions:
                r.uc.mem_write(a, rng.randbytes(n))
            r.write(obj + 0x1658, "<I", 0)
            mode = rng.choice([3, 4, 6])
            r.write(source + 0xB0, "<B", mode)
            r.write(source + 0xEB, "<B", case % 2)
            cycle = rng.choice([0, 1, 0xFFFFFFFF, rng.getrandbits(32)])
            r.write(source + 0x18, "<I", cycle)
            r.write(
                obj + 0x1678,
                "<I",
                rng.choice([cycle, (cycle - 1) & 0xFFFFFFFF, rng.getrandbits(32)]),
            )
            r.write(r.symbol("g_dbgInjectedPenId"), "<I", rng.choice([0, 123456]))
            before = [bytes(r.uc.mem_read(a, n)) for a, n in regions]
            run(obj, output, source)
            expected = [bytes(r.uc.mem_read(a, n)) for a, n in regions]
            for (a, n), data in zip(regions, before):
                r.uc.mem_write(a, data)
            r.call(0x5EF868, obj, output, source)
            for index, ((a, n), data) in enumerate(zip(regions, expected)):
                self.assertEqual(bytes(r.uc.mem_read(a, n)), data, (case, index))

import os
import random
import unittest


@unittest.skipUnless(
    os.environ.get("DUO2_STOCK_LIBRARY"), "private oracle not supplied"
)
class ManagerTrackingTests(unittest.TestCase):
    def test_complete_memory(self):
        from stock_runtime import StockRuntime
        from reference_pen_manager_tracking_hook import run_manager_tracking

        r = StockRuntime(os.environ["DUO2_STOCK_LIBRARY"])
        rng = random.Random(2026110982)
        obj, source, target = [r.alloc(n) for n in (0x1C40, 32, 8)]
        spans = [(obj, 0x1C40), (source, 32), (target, 8)]
        for case in range(12000):
            for p, n in spans:
                r.uc.mem_write(p, rng.randbytes(n))
            r.write(
                obj + 0x128,
                "<i",
                rng.choice([-2147483648, -1, 0, 1, 2, 10, 2147483647]),
            )
            r.write(obj + 0x13C, "<I", rng.randrange(5))
            r.write(source + 1, "<B", rng.randrange(10))
            address = 0x36560C if case % 3 else 0x5EAE3C
            args = (
                [obj, source, rng.randrange(4)] if case % 3 else [obj, source, target]
            )
            before = [bytes(r.uc.mem_read(p, n)) for p, n in spans]
            run_manager_tracking(r, address, args)
            expected = [bytes(r.uc.mem_read(p, n)) for p, n in spans]
            for (p, n), data in zip(spans, before):
                r.uc.mem_write(p, data)
            r.call(address, *args)
            for index, ((p, n), data) in enumerate(zip(spans, expected)):
                self.assertEqual(
                    bytes(r.uc.mem_read(p, n)), data, (case, index, hex(address))
                )

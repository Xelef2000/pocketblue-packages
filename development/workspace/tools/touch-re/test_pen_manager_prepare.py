import os, random, unittest


@unittest.skipUnless(
    os.environ.get("DUO2_STOCK_LIBRARY"), "private oracle not supplied"
)
class ManagerPrepareTests(unittest.TestCase):
    def test_complete_memory(self):
        from stock_runtime import StockRuntime
        from reference_pen_manager_prepare_hook import run_manager_prepare

        r = StockRuntime(os.environ["DUO2_STOCK_LIBRARY"])
        rng = random.Random(2026110985)
        obj, source, cfg, history = [r.alloc(n) for n in (0x3520, 0x1360, 0xD00, 0x170)]
        get = lambda p: r.read(p, "<Q")[0]
        database, guard, feedback, fguard, posture, pguard = [
            get(p) for p in (0xC2DF90, 0xC2DF88, 0xC2E080, 0xC2E078, 0xC2DFD0, 0xC2DFC8)
        ]
        r.write(database, "<Q", cfg)
        r.write(guard, "<B", 1)
        spans = [
            (obj, 0x3520),
            (source, 0x1360),
            (feedback, 0x348),
            (fguard, 8),
            (posture, 0x48),
            (pguard, 8),
        ]
        addresses = (0x64B488, 0x2EF6A8, 0x3617EC, 0x361554, 0x3652D4)
        for case in range(12000):
            for p, n in spans:
                r.uc.mem_write(p, rng.randbytes(n))
            r.uc.mem_write(cfg, rng.randbytes(0xD00))
            r.uc.mem_write(history, rng.randbytes(0x170))
            r.write(obj + 0x34F8, "<Q", history)
            r.write(source + 0x30, "<I", rng.randrange(17))
            r.write(
                source + 0x134C,
                "<f",
                rng.choice(
                    [
                        0.0,
                        -0.0,
                        8.0,
                        rng.uniform(-1000, 1000),
                        float("inf"),
                        float("-inf"),
                        float("nan"),
                    ]
                ),
            )
            r.write(obj + 0x354, "<I", rng.randrange(3))
            r.write(cfg + 0xCD0, "<B", rng.randrange(3))
            r.write(cfg + 0x38, "<B", rng.randrange(5))
            r.write(cfg + 0x863, "<B", rng.randrange(2))
            r.write(fguard, "<Q", rng.randrange(2))
            r.write(pguard, "<Q", rng.randrange(2))
            address = addresses[case % 5]
            args = (
                [rng.randrange(256), source]
                if address == 0x64B488
                else [feedback, rng.randrange(4)]
                if address == 0x2EF6A8
                else [obj, source]
            )
            before = [bytes(r.uc.mem_read(p, n)) for p, n in spans]
            expected_return = run_manager_prepare(r, address, args)
            expected = [bytes(r.uc.mem_read(p, n)) for p, n in spans]
            for (p, n), data in zip(spans, before):
                r.uc.mem_write(p, data)
            actual_return = r.call(address, *args)
            if expected_return is not None:
                self.assertEqual(actual_return, expected_return, (case, hex(address)))
            for index, ((p, n), data) in enumerate(zip(spans, expected)):
                actual = bytes(r.uc.mem_read(p, n))
                self.assertEqual(
                    actual,
                    data,
                    (
                        case,
                        index,
                        hex(address),
                        [
                            (hex(i), a, b)
                            for i, (a, b) in enumerate(zip(actual, data))
                            if a != b
                        ][:12],
                    ),
                )

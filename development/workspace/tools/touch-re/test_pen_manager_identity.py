import os, random, unittest


@unittest.skipUnless(
    os.environ.get("DUO2_STOCK_LIBRARY"), "private oracle not supplied"
)
class ManagerIdentityTests(unittest.TestCase):
    def test_complete_memory(self):
        from stock_runtime import StockRuntime
        from reference_pen_manager_identity_hook import run_identity

        r = StockRuntime(os.environ["DUO2_STOCK_LIBRARY"])
        rng = random.Random(2026110984)
        obj, history = [r.alloc(n) for n in (0x3520, 0x170)]
        spans = [(obj, 0x3520), (history, 0x170)]
        addresses = (
            0x6876A0,
            0x687964,
            0x69CE28,
            0x69CE34,
            0x69C2D4,
            0x69C134,
            0x69C2E4,
            0x367218,
            0x361D64,
        )
        for case in range(18000):
            for p, n in spans:
                r.uc.mem_write(p, rng.randbytes(n))
            r.write(obj + 0x34F8, "<Q", history)
            r.write(obj, "<B", rng.randrange(10))
            r.write(history + 0x46, "<2B", rng.randrange(9), rng.randrange(8))
            for i in range(8):
                r.write(history + 0x49 + i * 29, "<I", rng.randrange(5))
                r.write(history + 0x5C + i * 29, "<B", rng.randrange(5))
                r.write(history + 0x65 + i * 29, "<B", rng.randrange(3))
            r.write(history + 0x30, "<2I", rng.randrange(5), rng.randrange(5))
            for off in (0x1B60, 0x2C2, 0x4EA, 0x4EB):
                r.write(obj + off, "<B", rng.randrange(2))
            r.write(history + 0x168, "<B", rng.randrange(2))
            r.write(history + 0x134, "<B", rng.choice([0, 1, 255]))
            r.write(obj + 0x474, "<I", rng.randrange(5))
            r.write(obj + 0x47C, "<B", rng.choice([0, 1, 2, 255]))
            for i in range(9):
                r.write(obj + 5 + i * 32, "<B", rng.randrange(4))
            address = addresses[case % len(addresses)]
            pointer = (
                obj
                if address in (0x367218, 0x361D64)
                else history + 0x2C
                if address in (0x69C2D4, 0x69C134, 0x69C2E4)
                else history
            )
            value = (
                rng.getrandbits(32)
                if address == 0x687964
                else rng.choice([0, 1, 2, 3, 4, 255, 0xFFFFFFFF])
            )
            args = [pointer, value, rng.randrange(4)]
            before = [bytes(r.uc.mem_read(p, n)) for p, n in spans]
            expected_return = run_identity(r, address, args)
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

import os, random, struct, unittest


@unittest.skipUnless(
    os.environ.get("DUO2_STOCK_LIBRARY"), "private oracle not supplied"
)
class RecentHistoryTests(unittest.TestCase):
    def test_complete_memory(self):
        from stock_runtime import StockRuntime
        from unicorn import arm64_const as arm
        from reference_pen_recent_history_hook import run_recent

        r = StockRuntime(os.environ["DUO2_STOCK_LIBRARY"])
        rng = random.Random(2026110987)
        history, output = r.alloc(0x170), r.alloc(8)
        obj = history + 0x2C
        initialized = r.read(0xC2E988, "<Q")[0]
        now = 1700000000
        r.callbacks["time"] = lambda *unused: now
        r.callbacks["rand"] = lambda *unused: 1234567
        r.callbacks["srand"] = lambda *unused: 0

        def difftime(a, b, *unused):
            a = a if a < 2**63 else a - 2**64
            b = b if b < 2**63 else b - 2**64
            r.uc.reg_write(
                arm.UC_ARM64_REG_D0,
                struct.unpack("<Q", struct.pack("<d", float(a - b)))[0],
            )

        r.callbacks["difftime"] = difftime
        spans = [(history, 0x170), (output, 8), (initialized, 8)]
        addresses = (0x64B42C, 0x69B534, 0x69B400, 0x69B190, 0x687684)
        for case in range(9000):
            for p, n in spans:
                r.uc.mem_write(p, rng.randbytes(n))
            size = rng.randrange(9)
            current = rng.randrange(max(size, 1))
            ids = [rng.getrandbits(32) for _ in range(8)]
            r.write(obj + 0x1A, "<3B", size, current, rng.randrange(max(size, 1)))
            r.write(obj, "<I", ids[current] if size else 0)
            r.write(obj + 0x116, "<B", rng.randrange(2) if size else 0)
            r.write(obj + 0x108, "<B", rng.choice([0, 1, 2, 255]))
            r.write(initialized, "<Q", rng.randrange(2))
            for i in range(8):
                r.write(obj + 0x1D + i * 29, "<I", ids[i])
                r.write(
                    obj + 0x2F + i * 29,
                    "<2B",
                    rng.randrange(9),
                    rng.choice([0, 1, 2, 3, 4, 255]),
                )
                r.write(
                    obj + 0x31 + i * 29, "<q", now + rng.randrange(-2000000, 2000001)
                )
                r.write(obj + 0x39 + i * 29, "<B", rng.randrange(3))
            address = addresses[case % 5]
            identity = rng.choice([0, rng.getrandbits(32), *ids[:size]])
            args = [obj, identity, rng.randrange(3)]
            if address == 0x64B42C:
                args = [identity, output, output + 2]
            elif address == 0x69B534:
                args = [obj, rng.randrange(256), rng.randrange(65536)]
            elif address == 0x69B400:
                args = [obj, rng.randrange(4), 0]
            elif address == 0x687684:
                args[0] = history
            before = [bytes(r.uc.mem_read(p, n)) for p, n in spans]
            run_recent(r, address, args)
            expected = [bytes(r.uc.mem_read(p, n)) for p, n in spans]
            for (p, n), data in zip(spans, before):
                r.uc.mem_write(p, data)
            r.call(address, *args)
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

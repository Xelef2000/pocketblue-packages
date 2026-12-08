import os, random, unittest


@unittest.skipUnless(
    os.environ.get("DUO2_STOCK_LIBRARY"), "private oracle not supplied"
)
class CompensationTests(unittest.TestCase):
    def test_complete_memory(self):
        from stock_runtime import StockRuntime
        from reference_pen_mag_compensation_hook import threshold, compensation

        r = StockRuntime(os.environ["DUO2_STOCK_LIBRARY"])
        rng = random.Random(2026110975)
        obj, source, cfg, raw, jnr, selection, topology, regions, flags, powers, out = [
            r.alloc(n)
            for n in (
                0x600,
                0x68,
                0x400,
                0x600,
                0x200,
                0x400,
                0x50,
                0x20,
                0x200,
                0x80,
                8,
            )
        ]
        spans = [(obj, 0x600), (source, 0x68), (out, 8)]
        for case in range(12000):
            for p, n in [
                (cfg, 0x400),
                (raw, 0x600),
                (jnr, 0x200),
                (selection, 0x400),
                (topology, 0x50),
                (regions, 0x20),
                (flags, 0x200),
                (powers, 0x80),
                *spans,
            ]:
                r.uc.mem_write(p, rng.randbytes(n))
            r.write(obj, "<4Q", topology, cfg, selection, jnr)
            r.write(topology + 8, "<Q", regions)
            r.write(topology + 0x20, "<I", rng.randrange(4))
            r.write(topology + 0x44, "<I", rng.randrange(3))
            r.write(cfg + 600, "<f", rng.uniform(0, 2))
            r.write(source, "<Q", raw)
            r.write(source + 0x18, "<Q", powers)
            r.write(source + 0x28, "<2Q", flags, flags + 256)
            r.write(source + 0x50, "<Q", jnr)
            mode = rng.randrange(6)
            r.write(source + 0x41, "<B", mode)
            r.write(source + 0x48, "<B", rng.randrange(3))
            r.write(obj + 0xE0, "<B", rng.choice([mode, 9]))
            r.write(obj + 0x5AC, "<B", rng.randrange(2))
            for a in range(2):
                for local in range(2):
                    base = obj + 0x20 + a * 0x30 + local * 0x60
                    r.write(
                        base + 8,
                        "<18h",
                        *[rng.randrange(-3000, 3001) for _ in range(18)],
                    )
                    r.write(base + 0x2C, "<2B", 10, 18)
            # Exercise initialized and freshly selected compensation snapshots.
            for a in range(2):
                r.write(jnr + a * 24 + 8, "<B", rng.choice([0, 1, 255]))
                r.write(jnr + a * 24 + 0x14, "<B", rng.choice([0, 1, 255]))
            for m in range(6):
                r.write(selection + m * 0x58 + 0x48, "<I", rng.randrange(3))
                r.write(selection + m * 0x58 + 0x50, "<I", rng.randrange(3))
                for k in (0x4C, 0x4E, 0x54, 0x56):
                    r.write(
                        selection + m * 0x58 + k,
                        "<2B",
                        rng.randrange(10),
                        rng.randrange(16),
                    )
            for a in range(2):
                for i in range(16):
                    r.write(raw + a * 0x300 + i * 0x30 + 0x2C, "<2B", 10, 18)
            axis = rng.randrange(2)
            if case % 2:
                address = 0x690B7C
                args = (obj, source, rng.randrange(16), axis)
            else:
                address = 0x690C94
                args = (
                    obj,
                    source,
                    out,
                    axis,
                    rng.randrange(7, 22),
                    rng.randrange(2),
                    rng.randrange(2),
                    rng.randrange(2),
                )
            before = [bytes(r.uc.mem_read(p, n)) for p, n in spans]
            expected_return = (threshold if case % 2 else compensation)(r, *args)
            expected = [bytes(r.uc.mem_read(p, n)) for p, n in spans]
            for (p, n), data in zip(spans, before):
                r.uc.mem_write(p, data)
            actual_return = r.call(address, *args)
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
                        ][:16],
                    ),
                )

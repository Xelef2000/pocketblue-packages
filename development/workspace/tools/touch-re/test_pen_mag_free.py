import os, random, unittest


@unittest.skipUnless(
    os.environ.get("DUO2_STOCK_LIBRARY"), "private oracle not supplied"
)
class FreeTests(unittest.TestCase):
    def test_complete_memory(self):
        from stock_runtime import StockRuntime
        from reference_pen_mag_free_hook import search_free, process_free

        r = StockRuntime(os.environ["DUO2_STOCK_LIBRARY"])
        rng = random.Random(2026110976)
        obj, source, cfg, raw, lookup, topology, regions, flags, roi, work, state = [
            r.alloc(n)
            for n in (0x600, 0x68, 0x400, 0x600, 0x60, 0x50, 0x20, 0x200, 4, 12, 4)
        ]
        spans = [(obj, 0x600), (source, 0x68), (work, 12), (state, 4)]
        for case in range(12000):
            for p, n in [
                (cfg, 0x400),
                (raw, 0x600),
                (lookup, 0x60),
                (topology, 0x50),
                (regions, 0x20),
                (flags, 0x200),
                *spans,
            ]:
                r.uc.mem_write(p, rng.randbytes(n))
            r.write(obj, "<2Q", topology, cfg)
            r.write(obj + 0x5A4, "<I", rng.randrange(4))
            r.write(obj + 0x5AD, "<B", rng.randrange(2))
            r.write(obj + 0x5AE, "<9B", *[rng.randrange(1, 5) for _ in range(9)])
            r.write(topology + 8, "<Q", regions)
            r.write(topology + 0x20, "<I", rng.randrange(4))
            r.write(topology + 0x44, "<I", rng.randrange(3))
            r.write(cfg + 600, "<f", rng.uniform(0.25, 2))
            r.write(source, "<2Q", raw, roi)
            r.write(source + 0x28, "<2Q", flags, flags + 256)
            mode = rng.randrange(6)
            r.write(source + 0x41, "<B", mode)
            r.write(source + 0x48, "<B", rng.randrange(3))
            r.write(roi, "<4B", 10, 18, 10, 18)
            for i in range(256):
                r.write(flags + i, "<B", rng.randrange(2))
                r.write(flags + 256 + i, "<B", rng.randrange(2))
            for i in range(16):
                for axis in range(2):
                    r.write(
                        raw + i * 0x30 + axis * 0x300 + 8,
                        "<18h",
                        *[rng.randrange(-2000, 2001) for _ in range(18)],
                    )
                    r.write(
                        raw + i * 0x30 + axis * 0x300 + 0x2C,
                        "<4B",
                        10,
                        18,
                        rng.randrange(10, 19),
                        0,
                    )
                r.write(
                    obj + 0x124 + i * 0x48,
                    "<18I",
                    *[rng.randrange(100000) for _ in range(18)],
                )
            bit = rng.randrange(6)
            axis = rng.randrange(2)
            ring = rng.randrange(2)
            primary = rng.randrange(2)
            retain = rng.randrange(2)
            indices = [rng.randrange(16), rng.randrange(16)]
            if case % 5 == 0:
                indices[rng.randrange(2)] = 255
            r.write(lookup + bit * 12 + 4, "<2B", *indices)
            chosen = (
                0 if indices[1] == 255 else 1 if indices[0] == 255 else rng.randrange(2)
            )
            r.write(work, "<2B", rng.randrange(8, 21), 4)
            r.write(work + 4, "<I", axis)
            r.write(work + 8, "<3B", indices[chosen], chosen, 1 - chosen)
            r.write(
                cfg + 0x25C,
                "<4B",
                rng.randrange(1, 5),
                1,
                rng.randrange(3),
                rng.randrange(3),
            )
            if case % 2:
                address = 0x68F910
                args = (obj, source, work, bit, lookup, axis, primary, ring, retain)
                run = process_free
            else:
                address = 0x68F0A0
                args = (obj, source, work, bit, state, lookup, axis, ring)
                run = search_free
            before = [bytes(r.uc.mem_read(p, n)) for p, n in spans]
            expected_return = run(r, *args)
            expected = [bytes(r.uc.mem_read(p, n)) for p, n in spans]
            for (p, n), data in zip(spans, before):
                r.uc.mem_write(p, data)
            if len(args) > 8:
                r.write(0x50FF000, "<Q", args[8])
            actual_return = r.call(address, *args[:8])
            self.assertEqual(
                actual_return & 0xFFFFFFFF, expected_return, (case, hex(address))
            )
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

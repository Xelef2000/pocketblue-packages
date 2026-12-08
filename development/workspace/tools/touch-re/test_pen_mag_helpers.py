import os, random, unittest


@unittest.skipUnless(
    os.environ.get("DUO2_STOCK_LIBRARY"), "private oracle not supplied"
)
class MagHelperTests(unittest.TestCase):
    def test_complete_memory(self):
        from stock_runtime import StockRuntime
        from reference_pen_mag_helpers_hook import run_mag_helper, ENTRIES

        r = StockRuntime(os.environ["DUO2_STOCK_LIBRARY"])
        rng = random.Random(2026110974)
        obj, source, cfg, raw, jnr, lookup, noise, flags, data, out = [
            r.alloc(n)
            for n in (0x600, 0x68, 0x400, 0x600, 0x40, 0x60, 0x240, 0x300, 0x20, 0x40)
        ]
        spans = [(obj, 0x600), (source, 0x68), (out, 0x40), (data, 0x20)]
        for case in range(18000):
            for pointer, size in [
                (cfg, 0x400),
                (raw, 0x600),
                (jnr, 0x40),
                (lookup, 0x60),
                (noise, 0x240),
                (flags, 0x300),
                *spans,
            ]:
                r.uc.mem_write(pointer, rng.randbytes(size))
            r.write(obj + 8, "<Q", cfg)
            r.write(obj + 0x5A4, "<2I", rng.randrange(5), rng.randrange(5))
            r.write(source, "<Q", raw)
            r.write(source + 0x28, "<3Q", flags + 128, flags + 384, noise)
            r.write(source + 0x50, "<Q", jnr)
            mode = rng.randrange(7)
            r.write(source + 0x41, "<B", mode)
            r.write(source + 0x48, "<B", rng.randrange(3))
            bit = rng.randrange(6)
            ring = rng.randrange(2)
            axis = rng.randrange(2)
            for i in range(6):
                r.write(
                    lookup + i * 12 + 4, "<2B", rng.randrange(16), rng.randrange(16)
                )
            r.write(data, "<4Q", raw, obj + 0x124, raw + 0x300, obj + 0x148)
            address = ENTRIES[case % len(ENTRIES)]
            if address == 0x6909A0:
                args = (obj, rng.randrange(6))
            elif address == 0x6909B0:
                args = (obj, mode)
            elif address == 0x68ED30:
                args = (obj,)
            elif address == 0x68E92C:
                args = (obj, bit % 2 if mode == 0 else bit, mode, out, out + 1)
            elif address == 0x6909D0:
                args = (obj, mode, out, lookup, bit, out + 2)
            elif address == 0x690B08:
                args = (
                    obj,
                    out,
                    out + 4,
                    out + 8,
                    out + 12,
                    data,
                    rng.randrange(2),
                    rng.randrange(9),
                )
            elif address == 0x68D7C8:
                args = (obj, source, out)
            elif address == 0x690AC0:
                args = (obj, source, ring, rng.randrange(2), axis)
            elif address == 0x690A20:
                args = (obj, source, data, axis, lookup, bit)
            elif address == 0x68EA14:
                args = (obj, source)
            else:
                args = (obj, source, bit, lookup, ring)
            before = [bytes(r.uc.mem_read(p, n)) for p, n in spans]
            expected_return = run_mag_helper(r, address, args)
            expected = [bytes(r.uc.mem_read(p, n)) for p, n in spans]
            for (p, n), value in zip(spans, before):
                r.uc.mem_write(p, value)
            actual_return = r.call(address, *args)
            if expected_return is not None:
                self.assertEqual(actual_return, expected_return, (case, hex(address)))
            for index, ((p, n), value) in enumerate(zip(spans, expected)):
                actual = bytes(r.uc.mem_read(p, n))
                self.assertEqual(
                    actual,
                    value,
                    (
                        case,
                        index,
                        hex(address),
                        [
                            (hex(i), a, b)
                            for i, (a, b) in enumerate(zip(actual, value))
                            if a != b
                        ][:16],
                    ),
                )

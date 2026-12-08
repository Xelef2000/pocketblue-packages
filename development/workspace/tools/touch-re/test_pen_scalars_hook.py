import os, random, unittest


@unittest.skipUnless(
    os.environ.get("DUO2_STOCK_LIBRARY"), "private oracle not supplied"
)
class ScalarBridgeOracleTests(unittest.TestCase):
    def test_complete_memory(self):
        from stock_runtime import StockRuntime
        from reference_pen_scalars_hook import install_reference_pen_scalars, ENTRIES

        native = StockRuntime(os.environ["DUO2_STOCK_LIBRARY"])
        owned = StockRuntime(os.environ["DUO2_STOCK_LIBRARY"])
        install_reference_pen_scalars(owned)
        sizes = (0x400, 0x300, 0xC0, 4, 1, 1)
        blocks = []
        for r in (native, owned):
            blocks.append([r.alloc(n) for n in sizes])
        self.assertEqual(*blocks)
        obj, cfg, report, port, a, b = blocks[0]
        rng = random.Random(2026110908)
        for case in range(12000):
            address = list(ENTRIES)[case % 6]
            for ptr, n in zip(blocks[0], sizes):
                native.uc.mem_write(ptr, rng.randbytes(n))
            native.write(obj, "<Q", cfg)
            native.write(obj + 0x20, "<Q", cfg)
            native.write(a, "<B", rng.randrange(2))
            native.write(b, "<B", rng.randrange(2))
            if address == 0x64A8CC:
                native.write(cfg + 0x2D0, "<f", rng.random())
                native.write(cfg + 0x2DC, "<H", rng.randrange(65536))
                native.write(obj + 0x20, "<H", rng.randrange(65536))
                native.write(report + 0xA8, "<I", rng.randrange(6))
                args = (obj, report)
            elif address == 0x687CB4:
                native.write(
                    obj + 0xB8,
                    "<IBB",
                    rng.randrange(3),
                    rng.randrange(2),
                    rng.randrange(256),
                )
                args = (obj, rng.randrange(4))
            elif address == 0x691AAC:
                native.write(obj + 0x28, "<BB", rng.randrange(256), rng.randrange(2))
                native.write(port, "<I", rng.randrange(5))
                args = (obj, port, report, *[rng.randrange(2**32) for _ in range(4)])
            elif address == 0x691D40:
                args = (obj, a, b, *[rng.randrange(2**32) for _ in range(4)])
            else:
                native.write(port, "<I", rng.randrange(3))
                native.write(obj + 0x30, "<I", rng.randrange(3))
                native.write(
                    obj + 0x2A,
                    "<BBB",
                    rng.randrange(256),
                    rng.randrange(256),
                    rng.randrange(2),
                )
                args = (
                    (obj, port, a, b)
                    if address == 0x691D78
                    else (obj, port, rng.choice((0, 1, 2, 3, 255)), a, b)
                )
            for ptr, n in zip(blocks[0], sizes):
                owned.uc.mem_write(ptr, bytes(native.uc.mem_read(ptr, n)))
            x = native.call(address, *args)
            y = owned.call(address, *args)
            if address in (0x687CB4, 0x691AAC):
                self.assertEqual(x, y, (case, hex(address)))
            for ptr, n in zip(blocks[0], sizes):
                x = bytes(native.uc.mem_read(ptr, n))
                y = bytes(owned.uc.mem_read(ptr, n))
                if x != y:
                    self.fail(
                        (
                            case,
                            hex(address),
                            hex(ptr - obj),
                            [
                                (hex(i), v, w)
                                for i, (v, w) in enumerate(zip(x, y))
                                if v != w
                            ][:20],
                        )
                    )

import os
import random
import unittest


@unittest.skipUnless(
    os.environ.get("DUO2_STOCK_LIBRARY"), "private oracle not supplied"
)
class BeaconTransferTests(unittest.TestCase):
    def test_complete_memory(self):
        from stock_runtime import StockRuntime
        from reference_pen_beacon_transfer_hook import (
            run_beacon_transfer,
            vendor_entry,
            last_voltage,
        )

        r = StockRuntime(os.environ["DUO2_STOCK_LIBRARY"])
        output, source, voltage = [r.alloc(n) for n in (0x408, 0x448, 0x2000)]
        db = r.read(0xC2E238, "<Q")[0] + 0x2C
        spans = [
            (output, 0x408),
            (source, 0x448),
            (voltage, 0x2000),
            (db, 0x100),
            (0xD2ECD0, 8),
        ]
        rng = random.Random(2026110970)
        for case in range(18000):
            for pointer, size in spans[:-2]:
                r.uc.mem_write(pointer, rng.randbytes(size))
            r.write(db + 0x1A, "<2B", rng.randrange(2), rng.randrange(6))
            for index in range(6):
                r.write(db + index * 29 + 0x25, "<B", rng.randrange(2))
                r.write(db + index * 29 + 0x26, "<f", rng.uniform(0, 5))
            r.write(0xD2ECD0, "<Q", r.read(0xC2D900 + rng.randrange(41) * 8, "<Q")[0])
            address = (0x663544, 0x6635C8, 0x6635DC, 0x64B4C4, 0x69C094)[case % 5]
            r.write(voltage + 0x1A, "<B", rng.randrange(2))
            r.write(voltage + 0x1B, "<B", rng.randrange(256))
            vendor = rng.randrange(256)
            before = [bytes(r.uc.mem_read(a, n)) for a, n in spans]
            expected_return = None
            if address == 0x64B4C4:
                expected_return = vendor_entry(r, vendor)
                args = (vendor,)
            elif address == 0x69C094:
                expected_return = last_voltage(r, voltage, output)
                args = (voltage, output)
            else:
                run_beacon_transfer(r, address, 0, output, source)
                args = (0, output, source)
            expected = [bytes(r.uc.mem_read(a, n)) for a, n in spans]
            for (a, n), data in zip(spans, before):
                r.uc.mem_write(a, data)
            result = r.call(address, *args)
            if expected_return is not None:
                self.assertEqual(result, expected_return, case)
            for index, ((a, n), data) in enumerate(zip(spans, expected)):
                actual = bytes(r.uc.mem_read(a, n))
                self.assertEqual(
                    actual,
                    data,
                    (
                        case,
                        index,
                        hex(address),
                        [
                            (hex(i), x, y)
                            for i, (x, y) in enumerate(zip(actual, data))
                            if x != y
                        ][:12],
                    ),
                )

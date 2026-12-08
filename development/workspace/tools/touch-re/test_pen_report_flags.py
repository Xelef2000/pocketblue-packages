import itertools
import os
import unittest
from pen_report_flags import report_flags_pressure


class ReportFlagsTests(unittest.TestCase):
    def test_eraser_hover_is_not_contact(self):
        self.assertEqual(report_flags_pressure(1, 3, 0, 0, 123), (9, 0))
        self.assertEqual(report_flags_pressure(2, 3, 1, 0, 123), (25, 123))
        self.assertEqual(report_flags_pressure(0, 3, 1, 2, 123), (0, 0))


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private stock library not supplied')
class StockReportFlagsTests(unittest.TestCase):
    def test_all_bounded_state_combinations(self):
        from stock_runtime import StockRuntime
        r = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        manager, report, output = (r.alloc(n) for n in (0x100, 0x100, 32))
        # Invalid angle avoids unrelated orientation fields in this bounded test.
        r.write(report + 0x84, '<H', 65535)
        for track, tool, contact, accelerated, pressure in itertools.product(
                range(6), range(4), range(3), range(3), (0, 123, 4096, 65535)):
            r.write(report + 0xa8, '<I', track)
            r.write(report + 0x94, '<II', tool, contact)
            r.write(report + 0x88, '<H', pressure)
            r.call(0x5edbb0, manager, accelerated, output, report)
            actual = (r.read(output + 2, '<B')[0], r.read(output + 12, '<H')[0])
            self.assertEqual(actual, report_flags_pressure(track, tool, contact, accelerated, pressure),
                             (track, tool, contact, accelerated, pressure))

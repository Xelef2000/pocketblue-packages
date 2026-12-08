import os
import struct
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private stock library not supplied')
class DigitalTraceTests(unittest.TestCase):
    def test_entry_return_capture_does_not_change_leaf_results(self):
        from stock_runtime import StockRuntime
        from pen_digital_trace import install_digital_trace
        r = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        obj, caller = r.alloc(0x200), r.alloc(16)
        # Minimal real ARM64 caller: save LR, BL leaf, restore LR, RET.
        displacement = (0x687cb4 - (caller + 4)) // 4
        r.uc.mem_write(caller, struct.pack('<4I', 0xa9bf7bfd,
                                           0x94000000 | (displacement & 0x3ffffff),
                                           0xa8c17bfd, 0xd65f03c0))
        time = [100]
        trace = install_digital_trace(r, lambda: time[0], (100, 110))
        for signal, expected in ((0, 2), (3, 2), (3, 2), (3, 2), (3, 1)):
            self.assertEqual(r.call(caller, obj, signal), expected)
            event = trace['events'][-1]
            self.assertEqual(event['return_w0'], expected)
            self.assertEqual(event['after']['state_pending_count'], list(r.read(obj + 0xb8, '<IBB')))
        self.assertEqual(len(trace['events']), 5)
        time[0] = 111
        self.assertEqual(r.call(caller, obj, 1), 0)
        self.assertEqual(len(trace['events']), 5)

    def test_decoded_flag_write_is_observed_without_modification(self):
        from stock_runtime import StockRuntime
        from pen_digital_trace import install_digital_trace
        r = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        obj, cfg, src = r.alloc(0x1800), r.alloc(0x300), r.alloc(0x100)
        caller, writer = r.alloc(16), r.alloc(8)
        r.write(obj, '<Q', cfg)
        r.write(src + 0xb0, '<B', 3)
        displacement = (0x5f1230 - (caller + 4)) // 4
        r.uc.mem_write(caller, struct.pack('<4I', 0xa9bf7bfd,
                                           0x94000000 | (displacement & 0x3ffffff),
                                           0xa8c17bfd, 0xd65f03c0))
        # STRH w1, [x0, #0xdc]; RET. Hook sees the write before it occurs.
        r.uc.mem_write(writer, struct.pack('<2I', 0x79000001 | (0x6e << 10), 0xd65f03c0))
        time = [100]
        trace = install_digital_trace(r, lambda: time[0], (100, 110))
        r.call(caller, obj, src)
        r.call(writer, src, 0x0101)
        self.assertEqual(r.read(src + 0xdc, '<BB'), (1, 1))
        self.assertEqual(len(trace['decoded_flag_writes']), 1)
        self.assertEqual(trace['decoded_flag_writes'][0]['bytes'], [1, 1])
        self.assertEqual(trace['decoded_flag_writes'][0]['pc'], hex(writer))
        time[0] = 111
        r.call(writer, src, 0)
        self.assertEqual(len(trace['decoded_flag_writes']), 1)
        self.assertEqual(r.read(src + 0xdc, '<BB'), (0, 0))

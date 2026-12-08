"""Synthetic call-flow checks; only the private emulator's code is modified."""
import os
import struct
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private stock library not supplied')
class PositionTraceTests(unittest.TestCase):
    def test_path_counts_are_scoped_to_position_calls(self):
        from stock_runtime import StockRuntime
        from pen_position_trace import install_position_trace
        r = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        obj, output, inp = r.alloc(0xe00), r.alloc(0x88), r.alloc(0x1000)
        caller = r.alloc(16)

        def call_stub(address, target):
            delta = (target - (address + 4)) // 4
            r.uc.mem_write(address, struct.pack('<4I', 0xa9bf7bfd,
                0x94000000 | (delta & 0x3ffffff), 0xa8c17bfd, 0xd65f03c0))

        call_stub(caller, 0x663f50)
        call_stub(0x663f50, 0x668290)
        r.uc.mem_write(0x668290, struct.pack('<I', 0xd65f03c0))
        now = [100]
        trace = install_position_trace(r, lambda: now[0], (100, 110))
        r.call(caller, obj, output, inp)
        self.assertEqual(len(trace['events']), 1)
        event = trace['events'][0]
        self.assertEqual(event['path_calls'], {'ink_com_tilt': 1})
        self.assertEqual(event['before'], event['after'])
        # The same leaf outside FindPosition must not attach to an old event.
        r.call(0x668290, obj)
        self.assertEqual(event['path_calls'], {'ink_com_tilt': 1})
        model = next(value for name, value in r.symbols.items()
                     if name.startswith('_ZN11PenPosition24PerformXgBoostPrediction'))
        call_stub(0x668290, model)
        r.uc.ctl_remove_cache(0x668290, 0x6682a0)
        r.uc.mem_write(model, struct.pack('<I', 0xd65f03c0))
        r.write(inp + 0xe4c, '<2I', 6, 7)
        r.write(inp + 0xca0, '<17Q', *range(17))
        r.write(inp + 0xd28, '<17Q', *range(17, 34))
        r.call(caller, obj, output, inp, 0, 4, 7, 1)
        self.assertEqual(trace['events'][-1]['model_calls'],
                         [{'model': 4, 'method': 7, 'history': 1}])
        self.assertEqual(trace['events'][-1]['extended_feature_state'], [{
            'stage': 'PerformXgBoostPrediction', 'auxiliary_offset_from_position': inp-obj,
            'methods': [6, 7], 'x': list(range(17)), 'y': list(range(17, 34))}])
        combine = 0x66fa8c
        call_stub(0x668290, combine)
        r.uc.ctl_remove_cache(0x668290, 0x6682a0)
        r.uc.mem_write(combine, struct.pack('<I', 0xd65f03c0))
        xbits = [2**64 - 1 - i for i in range(25)]
        ybits = list(range(25))
        r.uc.mem_write(obj + 0xb90, struct.pack('<25Q', *xbits))
        r.uc.mem_write(obj + 0xc58, struct.pack('<25Q', *ybits))
        rows = r.alloc(0x100)
        r.call(caller, obj, output, inp, rows, 0, 4, 7)
        self.assertEqual(trace['events'][-1]['prediction_features'],
                         [{'model': 4, 'method': 7, 'x': xbits, 'y': ybits}])
        now[0] = 111
        r.call(caller, obj, output, inp, rows)
        self.assertEqual(len(trace['events']), 3)

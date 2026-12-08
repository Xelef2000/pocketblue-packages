import itertools
import os
import unittest

from touch_single_handoff import single_handoff


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
class SingleHandoffOracleTests(unittest.TestCase):
    def test_tracker_gate_and_preserved_shared_state(self):
        from stock_runtime import StockRuntime
        r = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        array, track = r.alloc(32), r.alloc(0x210)
        r.write(r.symbol('g_EosTraceLoggingSeverity'), '<I', 0)
        r.write(r.symbol('_ZGVZN25TouchProcessingSharedData8InstanceEvE8instance'), '<B', 1)
        shared = r.symbol('_ZZN25TouchProcessingSharedData8InstanceEvE8instance')
        setter = r.symbol('_ZN25TouchProcessingSharedData21SetCurrentTouchSourceE14eREPORT_SOURCE')
        for source, status, pending, mode, border, enabled in itertools.product(
                range(3), range(6), range(2), range(3), (0, 1, 2), range(2)):
            r.write(array, '<Q', track)
            r.write(track+0xd4, '<I', status)
            r.write(track+0x154, '<2B', pending, enabled)
            r.write(track+0x10d, '<B', mode)
            r.write(track+0x1d4, '<B', border)
            r.call(setter, shared, source)
            r.write(shared+0x1c, '<2B', 0, 1)
            flag = single_handoff(source=source, status=status, pending=pending,
                                  mode=mode, border=border, enabled=enabled)
            r.call(0x5c681c, array)
            self.assertEqual(r.read(shared+0x1c, '<2B'),
                             (0, 1) if flag is None else (1, flag),
                             (source, status, pending, mode, border, enabled))
        r.write(array, '<Q', 0)
        r.write(shared+0x1c, '<2B', 1, 1)
        r.call(0x5c681c, array)
        self.assertEqual(r.read(shared+0x1c, '<2B'), (1, 1))

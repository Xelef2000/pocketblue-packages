"""Offline warm-average hypothesis, not an Android lifecycle implementation."""
import math
import struct


def install(runtime, snapshot, obj):
    raw = bytes.fromhex(snapshot['pen_history']['recent_db_hex'])
    if len(raw) != 0x11c or not raw[0x1a] or raw[0x1b] > 7:
        raise ValueError('Expected active recent pen')
    slot = raw[0x1b] * 29
    if not raw[slot + 0x25]:
        raise ValueError('No saved voltage average')
    average = struct.unpack_from('<f', raw, slot + 0x26)[0]
    pen_id = struct.unpack_from('<I', raw)[0]
    if not math.isfinite(average) or not 0 < average < 10:
        raise ValueError('Unbounded saved average')
    result = dict(scope='diagnostic reconstructed warm accumulator; not exact captured state',
                  pen_id=pen_id, average=average, applications=0, observed_pen_ids=[])
    def step():
        current = runtime.read(obj + 0x5c, '<I')[0]
        if current not in result['observed_pen_ids']:
            if len(result['observed_pen_ids']) >= 16:
                raise ValueError('Diagnostic pen identity bound exceeded')
            result['observed_pen_ids'].append(current)
        if result['applications'] or current != pen_id:
            return
        alpha = runtime.read(obj + 0x6c, '<f')[0]
        if not 0 < alpha < 1:
            raise ValueError('Invalid averaging coefficient')
        runtime.write(obj + 0x64, '<fI', average / (1 - alpha), 300)
        runtime.write(obj + 0x74, '<f', average)
        result['applications'] += 1

    return result, step

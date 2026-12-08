"""Read-only whole unmatched pass audit with explicit native entry state."""
from collections import Counter
from unicorn import UC_HOOK_CODE, arm64_const as arm
from oracle_touch_tracker_matching import snapshot, context_from_native
from touch_track_unmatched import needs_match
from touch_tracker_unmatched import handle_unmatched


def install(r):
    stats = dict(calls=0, actions=Counter())
    def entry(uc, address, size, unused):
        obj, frame = (uc.reg_read(getattr(arm, 'UC_ARM64_REG_X'+str(i))) for i in range(2))
        read = lambda ptr, fmt: r.read(ptr, fmt)[0]
        store = snapshot(r, obj)
        detected = read(obj+0x26e0, '<Q')
        report_base, count = read(detected, '<Q'), read(detected+0x3a, '<B')
        assert count <= 48
        incoming = [bytes(uc.mem_read(report_base+i*52, 52)) for i in range(count)]
        buffer_ptr = read(obj+8, '<Q')
        # The native matching buffer has fifteen three-byte entries and flags.
        buffer = bytearray(uc.mem_read(buffer_ptr, 48))
        contexts = {}
        if store.opened < store.active:
            for index in store.order:
                if needs_match(store.records[index][0x108], store.status(index)):
                    contexts[index] = context_from_native(r, obj, obj+0x20+index*0x1f0,
                                                         report_base, frame, 1, 0.)
        incoming, actions = handle_unmatched(store, incoming, enabled=buffer[0x2d],
                                             contexts=contexts, matching_buffer=buffer)
        def returned(uc, address, size, unused):
            uc.hook_del(handle)
            actual = snapshot(r, obj)
            for key in ('active', 'opened', 'identifier', 'order', 'histories', 'records'):
                assert getattr(actual, key) == getattr(store, key), (stats['calls'], key, actions)
            assert bytes(uc.mem_read(report_base, count*52)) == b''.join(incoming)
            assert bytes(uc.mem_read(buffer_ptr, 48)) == bytes(buffer)
            stats['calls'] += 1
            stats['actions'].update(actions)
        ret = uc.reg_read(arm.UC_ARM64_REG_LR)
        handle = uc.hook_add(UC_HOOK_CODE, returned, begin=ret, end=ret)
    r.uc.hook_add(UC_HOOK_CODE, entry, begin=0x5c6118, end=0x5c6118)
    return stats

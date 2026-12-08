"""Read-only tracker preparation and handoff-gate audits with entry snapshots."""
from unicorn import UC_HOOK_CODE, arm64_const as arm
from touch_tracker_store import TrackerStore
from touch_tracker_prepare import TrackerFrameState, TrackerPreparation, tracker_handoff


def install(r):
    stats = dict(preparations=0, tracks=0, feedback_calls=0, feedback_events=0)

    def entry(uc, address, size, unused):
        obj = uc.reg_read(arm.UC_ARM64_REG_X0)
        store = TrackerStore()
        base = obj+0x20
        store.records = [bytes(uc.mem_read(base+i*0x1f0, 0x1f0)) for i in range(20)]
        store.active, store.opened = r.read(obj+0x10, '<2B')
        node = r.read(obj, '<Q')[0]
        while node:
            index, remainder = divmod(node-base, 0x1f0)
            assert remainder == 0 and 0 <= index < 20 and index not in store.order
            store.order.append(index)
            node = r.read(node+0x190, '<Q')[0]
        if address == 0x5c681c:
            shared = r.symbol('_ZZN25TouchProcessingSharedData8InstanceEvE8instance')
            before = r.read(shared+0x1c, '<2B')
            flag = tracker_handoff(store, source=r.read(shared+0x24, '<I')[0])
            expected = before if flag is None else (1, flag)
        else:
            frame = uc.reg_read(arm.UC_ARM64_REG_X1)
            state = TrackerFrameState(*r.read(obj+0x2718, '<2B'))
            incoming = TrackerPreparation(r.read(frame+0x14, '<f')[0], r.read(frame+0x1a, '<B')[0],
                (r.read(frame+0x1c, '<B')[0], r.read(frame+0x1b, '<B')[0]),
                r.read(frame+0x1d, '<B')[0], r.read(frame+0x10, '<B')[0], r.read(frame+0x1e, '<B')[0])
            cfg = r.read(obj+0x2700, '<Q')[0]
            state.prepare(store, incoming, velocity_threshold=r.read(cfg+4, '<f')[0])

        def returned(uc, return_address, size, unused):
            uc.hook_del(handle)
            if address == 0x5c681c:
                assert r.read(shared+0x1c, '<2B') == expected
                stats['feedback_calls'] += 1
                stats['feedback_events'] += flag is not None
            else:
                assert bytes(uc.mem_read(base, 20*0x1f0)) == b''.join(store.records)
                assert r.read(obj+0x2718, '<2B') == (state.previous_flag, state.current_flag)
                assert r.read(obj+0x2708, '<2B') == state.blocked
                assert r.read(obj+0x18, '<2B') == (state.high_noise, state.enough_velocity)
                assert r.read(obj+0x14, '<f')[0] == state.delta
                assert r.read(obj+0x11, '<B')[0] == store.opened
                stats['preparations'] += 1
                stats['tracks'] += len(store.order)
        ret = uc.reg_read(arm.UC_ARM64_REG_LR)
        handle = uc.hook_add(UC_HOOK_CODE, returned, begin=ret, end=ret)
    for address in (0x5c5714, 0x5c681c):
        r.uc.hook_add(UC_HOOK_CODE, entry, begin=address, end=address)
    return stats

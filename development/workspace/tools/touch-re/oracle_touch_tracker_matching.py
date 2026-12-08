"""Read-only complete matching audit, including counters, reports and histories."""
from collections import Counter
from unicorn import UC_HOOK_CODE, arm64_const as arm
from touch_tracker_store import TrackerStore, TrackerInitializationProfile
from touch_tracker_matching import TrackerMatchingContext, match_single, add_finger, nearest_track
from touch_tracker_update import TrackerUpdateFrame
from oracle_touch_tracker_update import profile_from_native
from oracle_touch_tracker_kalman import frame_from_native
from reference_touch_match_policy_hook import read_policy
from reference_touch_velocity_hook import get_float


def history(r, obj):
    mapping = r.read(obj+0x118, '<Q')[0]
    start, count = r.read(obj+0x130, '<2Q')
    assert count <= 4096
    return [bytes(r.uc.mem_read(r.read(mapping+(i//512)*8, '<Q')[0]+(i % 512)*8, 8))
            for i in range(start, start+count)]


def normalized(record):
    data = bytearray(record)
    data[0x110:0x140] = bytes(48)
    data[0x190:0x198] = bytes(8)
    return bytes(data)


def snapshot(r, obj):
    store = TrackerStore()
    base = obj+0x20
    store.records = [normalized(r.uc.mem_read(base+i*0x1f0, 0x1f0)) for i in range(20)]
    store.histories = [history(r, base+i*0x1f0) for i in range(20)]
    store.active, store.opened = r.read(obj+0x10, '<2B')
    store.identifier = r.read(obj+0x1a, '<H')[0]
    node = r.read(obj, '<Q')[0]
    while node:
        index, remainder = divmod(node-base, 0x1f0)
        assert remainder == 0 and 0 <= index < 20 and index not in store.order
        store.order.append(index)
        node = r.read(node+0x190, '<Q')[0]
    return store


def context_from_native(r, obj, track, report, frame, source, squared):
    read = lambda ptr, fmt: r.read(ptr, fmt)[0]
    small, matching, prediction, fast = (read(ptr, '<Q') for ptr in (0xd2e3c8, 0xd2e3d0, 0xd2e3f8, 0xd2e418))
    topology = read(track+0x198, '<I')
    manager = read(read(0xd2e270, '<Q')+topology*8, '<Q')
    irregular = read(manager+0x488+0x2eaf, '<B')
    cfg = read(obj+0x26e8, '<Q')
    bounds = read(track+0x1a0, '<Q')
    frame_source = read(frame, '<B')
    admission = dict(profile=TrackerInitializationProfile(read(matching+0x56, '<B'),
        (read(small+4, '<B'), read(small+7, '<B'))), source=frame_source,
        kind=read(frame+1, '<B'), config_byte=read(obj+0x2719, '<B'), irregular=irregular,
        margin=read(obj+0x26f0, '<f'), bounds=r.read(cfg+0x18, '<2f'), blocked=r.read(obj+0x2708, '<2B'))
    closure = dict(config=dict(width=read(bounds+0x18, '<f'), height=read(bounds+0x1c, '<f'),
        high_noise=read(0xd2e3c0, '<B'), small_limit=read(small+(5 if frame_source == 0 else 8), '<B'),
        noise_limit=read(prediction+12, '<B'), fast_threshold=read(fast+4, '<f'),
        fast_limit=read(fast+8, '<B'), radius_step=read(matching+0x48, '<f')),
        frame=dict(source=frame_source, noise=read(frame+0x28, '<B'), delta=read(frame+0x24, '<f')),
        previous_source=read(r.symbol('_ZZN25TouchProcessingSharedData8InstanceEvE8instance')+0x20, '<I'))
    profile = profile_from_native(r, track, report, frame)
    kframe = frame_from_native(r, frame, profile.kalman)
    update_frame = TrackerUpdateFrame(kframe['interval'], kframe['source'], read(frame+3, '<B'),
        read(frame+2, '<B'), read(frame+0x2b, '<B'), irregular,
        kframe['thresholds'], kframe['snrs'], kframe['count'])
    return TrackerMatchingContext(admission, closure, profile, update_frame,
                                  read_policy(r, obj, track, report, frame, source, squared))


def install(r):
    stats = dict(calls=0, operations=Counter(), actions=Counter(), gates=Counter())
    def entry(uc, address, size, unused):
        args = [uc.reg_read(getattr(arm, 'UC_ARM64_REG_X'+str(i))) for i in range(5)]
        obj = args[0]
        store = snapshot(r, obj)
        if address == 0x5c6eb0:
            report, frame = args[1:3]
            index, squared = nearest_track(store, bytes(uc.mem_read(report, 52)))
            track = obj+0x20+(index or 0)*0x1f0
            source = 0
        else:
            track, report, frame, source = args[1:]
            index, rem = divmod(track-obj-0x20, 0x1f0)
            assert rem == 0 and 0 <= index < 20
            squared = get_float(uc, arm.UC_ARM64_REG_S0) if address == 0x5c62cc else 0.
        context = context_from_native(r, obj, track, report, frame, source, squared)
        buffer_ptr = r.read(obj+8, '<Q')[0]
        # Only the indexed accounting byte is part of this operation's contract.
        incoming = bytes(uc.mem_read(report, 52))
        slot = incoming[0x2b]
        buffer = bytearray(768)
        buffer[3*slot+2] = r.read(buffer_ptr+3*slot+2, '<B')[0]
        if address == 0x5c6fa4:
            incoming, action = add_finger(store, index, incoming, context=context, matching_buffer=buffer)
            gate = 'direct'
        elif index is None:
            incoming, _, _ = store.open(incoming, **context.admission)
            action, gate = 'open', 'no-candidate'
        else:
            incoming, action, gate = match_single(store, index, incoming, source, squared,
                context=context, matching_buffer=buffer)
        def returned(uc, address, size, unused):
            uc.hook_del(handle)
            actual = snapshot(r, obj)
            for key in ('active', 'opened', 'identifier', 'order', 'histories', 'records'):
                assert getattr(actual, key) == getattr(store, key), (hex(entry_address), stats['calls'], key, action, gate)
            assert bytes(uc.mem_read(report, 52)) == incoming
            assert r.read(buffer_ptr+3*slot+2, '<B')[0] == buffer[3*slot+2]
            stats['calls'] += 1
            stats['operations'][hex(entry_address)] += 1
            stats['actions'][action] += 1
            stats['gates'][gate] += 1
        entry_address = address
        ret = uc.reg_read(arm.UC_ARM64_REG_LR)
        handle = uc.hook_add(UC_HOOK_CODE, returned, begin=ret, end=ret)
    for address in (0x5c62cc, 0x5c6fa4, 0x5c6eb0):
        r.uc.hook_add(UC_HOOK_CODE, entry, begin=address, end=address)
    return stats

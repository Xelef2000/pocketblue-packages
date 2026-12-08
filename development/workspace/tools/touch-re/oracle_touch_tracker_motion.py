"""Owned motion-prefix comparison against the complete native entry path."""
from collections import Counter
from unicorn import UC_HOOK_CODE, arm64_const as arm
from touch_tracker_store import TrackerStore
from touch_tracker_motion import MotionPrefixProfile, motion_prefix


def profile_from_native(r, obj, report, frame):
    read = lambda ptr, fmt: r.read(ptr, fmt)[0]
    small = read(0xd2e3c8, '<Q')+(7 if read(frame, '<B') else 4)
    smooth = read(0xd2e408, '<Q')
    velocity = read(0xd2e3e8, '<Q')
    matching = read(0xd2e3d0, '<Q')
    prediction = read(0xd2e3f8, '<Q')
    iir = read(0xd2e420, '<Q')
    bounds = read(obj+0x1a0, '<Q')
    shared = r.symbol('_ZZN25TouchProcessingSharedData8InstanceEvE8instance')
    period = read(velocity+8, '<H')
    half = read(0xd2e428, '<H') if read(0xd2e430, '<B') & 1 else period >> 1
    weight, smoothing = (read(smooth, '<f'), read(smooth+4, '<B')) if read(report+0x30, '<B') == 1 else (0., 0)
    return MotionPrefixProfile(read(small, '<B'), read(small+2, '<B'), weight, smoothing,
        period, half, read(matching+0x58, '<B'), (read(iir+12, '<B'), *r.read(iir, '<3f')),
        dict(bounds=r.read(bounds+0x18, '<2f'), initial_threshold=read(matching+0x28, '<f'),
            edge_scale=read(matching+0x34, '<f'), noise_threshold=read(matching+0x2c, '<f'),
            noise=read(0xd2e3c0, '<B'), previous_source=read(shared+0x20, '<I'),
            direct_threshold=read(prediction+8, '<f')))


def install(r):
    pending = {}
    stats = dict(calls=0, branches=Counter())

    def entry(uc, address, size, unused):
        obj, report, frame = (uc.reg_read(getattr(arm, 'UC_ARM64_REG_X'+str(i))) for i in range(3))
        assert obj not in pending
        store = TrackerStore()
        store.records[0] = bytes(uc.mem_read(obj, 0x1f0))
        result = motion_prefix(store, 0, bytes(uc.mem_read(report, 52)),
            profile=profile_from_native(r, obj, report, frame), interval=r.read(frame+0x24, '<f')[0])
        pending[obj] = (store.records[0], report, result)

    def finished(uc, address, size, unused):
        obj = uc.reg_read(arm.UC_ARM64_REG_X19)
        record, report, result = pending.pop(obj)
        actual = bytes(uc.mem_read(obj, 0x1f0))
        assert actual == record, ('track', stats['calls'], [(hex(i), a, b) for i, (a, b) in enumerate(zip(actual, record)) if a != b][:12])
        assert bytes(uc.mem_read(report, 52)) == result[0]
        stats['calls'] += 1
        stats['branches'].update(result[3])
    r.uc.hook_add(UC_HOOK_CODE, entry, begin=0x5c73e0, end=0x5c73e0)
    r.uc.hook_add(UC_HOOK_CODE, finished, begin=0x5c7854, end=0x5c7854)
    return stats

"""Read-only whole Kalman-update audit with explicit configuration and entry state."""
from collections import Counter
from unicorn import UC_HOOK_CODE, arm64_const as arm
from touch_tracker_store import TrackerStore
from touch_tracker_kalman import TrackerKalmanProfile, update_kalman


def profile_from_native(r, obj):
    read = lambda ptr, fmt: r.read(ptr, fmt)[0]
    cfg, process = read(0xd2e3e0, '<Q'), read(0xd2e400, '<Q')
    cached = read(0xd2e438, '<Q') if read(0xd2e440, '<B') & 1 else cfg
    period = read(cached+8, '<H')
    half = read(0xd2e448, '<H') if read(0xd2e450, '<B') & 1 else period >> 1
    region = read(obj+0x1e8, '<Q')
    mode = read(region, '<B')
    return TrackerKalmanProfile(period, half, r.read(cfg+0x10, '<10H'), r.read(cfg+0x28, '<10H'),
        r.read(process, '<10I'), (r.read(cfg+0x48, '<10f'), r.read(cfg+0x70, '<10f')),
        read(cfg+0x98, '<f'), read(cfg+0x9c, '<f'), read(cfg+0x3c, '<H'), mode,
        bytes(r.uc.mem_read(region+0x1e4, 256)) if mode not in (0, 2) else b'')


def frame_from_native(r, frame, profile):
    source = r.read(frame, '<B')[0]
    count = r.read(frame+0x20, '<B')[0]
    thresholds = ()
    snrs = ()
    if source != 1:
        if profile.region_mode in (0, 2) and count >= 2:
            thresholds = r.read(r.read(frame+0x10, '<Q')[0], '<'+str(count-1)+'f')
        snrs = r.read(r.read(frame+0x18, '<Q')[0], '<256H')
    return dict(interval=r.read(frame+0x24, '<f')[0], source=source,
                thresholds=thresholds, snrs=snrs, count=count)


def install(r):
    stats = dict(calls=0, indexes=Counter())
    def entry(uc, address, size, unused):
        obj, frame = (uc.reg_read(getattr(arm, 'UC_ARM64_REG_X'+str(i))) for i in range(2))
        store = TrackerStore()
        store.records[0] = bytes(uc.mem_read(obj, 0x1f0))
        profile = profile_from_native(r, obj)
        indexes = update_kalman(store, 0, profile=profile, **frame_from_native(r, frame, profile))
        def returned(uc, address, size, unused):
            uc.hook_del(handle)
            assert bytes(uc.mem_read(obj, 0x1f0)) == store.records[0], ('track', stats['calls'])
            stats['calls'] += 1
            stats['indexes'][str(indexes)] += 1
        ret = uc.reg_read(arm.UC_ARM64_REG_LR)
        handle = uc.hook_add(UC_HOOK_CODE, returned, begin=ret, end=ret)
    r.uc.hook_add(UC_HOOK_CODE, entry, begin=0x5c9534, end=0x5c9534)
    return stats

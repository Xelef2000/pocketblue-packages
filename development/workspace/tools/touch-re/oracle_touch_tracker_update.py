"""Read-only complete matched-track update audit with explicit entry state."""
from collections import Counter
from unicorn import UC_HOOK_CODE, arm64_const as arm
from touch_tracker_store import TrackerStore
from touch_tracker_history import TrackerHistoryProfile
from touch_tracker_jitter import TrackerJitterProfile
from touch_tracker_update import TrackerUpdateProfile, TrackerUpdateFrame, update_track
from oracle_touch_tracker_motion import profile_from_native as motion_profile
from oracle_touch_tracker_kalman import profile_from_native as kalman_profile, frame_from_native


def profile_from_native(r, obj, report, frame):
    read = lambda ptr, fmt: r.read(ptr, fmt)[0]
    matching, pixel, jitter, bounds = (read(ptr, '<Q') for ptr in (0xd2e3d0, 0xd2e3f0, 0xd2e3d8, obj+0x1a0))
    history = TrackerHistoryProfile(r.read(bounds+0x18, '<2f'), r.read(pixel+4, '<3f'),
        read(pixel+0x20, '<f'), r.read(pixel+0x14, '<2f'), r.read(jitter+0x1c, '<2f'))
    topology = read(obj+0x198, '<I')
    managers = read(0xd2e270, '<Q')
    axis, length = 0, 0.
    if topology == 2:
        project = read(managers+16, '<Q')
        axis = read(project+0x75, '<B')
        length = read(project+0x18+axis*4, '<f')
    jitter_profile = TrackerJitterProfile(
        tuple(tuple(r.read(jitter+offset+source*0x20, '<6f') for source in range(2)) for offset in (0xc, 0x58)),
        r.read(read(obj+0x1b0, '<Q'), '<2B'), axis, length, read(jitter+0x98, '<f'),
        read(jitter+0x9c, '<B'), read(jitter+0x9d, '<B'))
    limits = {name: read(matching+offset, '<f') for name, offset in (
        ('fallback', 0x40), ('separation_extra', 0x50), ('new_extra', 0x44),
        ('stationary_noise', 0x2c), ('stationary', 0x28), ('error_threshold', 0x24),
        ('speed_threshold', 0x1c), ('speed_extra', 0x20), ('noise_extra', 0x30))}
    limits.update(table=tuple(r.read(matching+8+2*i, '<2B') for i in range(4)),
        noise=read(0xd2e3c0, '<B'), width=read(bounds+0x18, '<f'), height=read(bounds+0x1c, '<f'),
        edge_duration=read(pixel+0x2c, '<B'), edge_extra=read(pixel+0x1c, '<f'),
        maximum=read(matching+0x54, '<H'), minimum=read(matching+0x56, '<B'), minimum_duration=read(matching+0x5b, '<B'))
    general = read(obj+0x1a8, '<Q')
    region = read(obj+0x1b8, '<Q')
    return TrackerUpdateProfile(motion_profile(r, obj, report, frame), history, jitter_profile,
        kalman_profile(r, obj), limits, r.read(general+0xe7c, '<2H'), read(matching+0x5a, '<B'),
        r.read(region, '<5B') if region else None)


def install(r):
    stats = dict(calls=0, reasons=Counter(), input_samples=0, output_samples=0)
    def history(obj):
        mapping = r.read(obj+0x118, '<Q')[0]
        start, count = r.read(obj+0x130, '<2Q')
        assert count <= 4096
        return [bytes(r.uc.mem_read(r.read(mapping+(i//512)*8, '<Q')[0]+(i % 512)*8, 8))
                for i in range(start, start+count)]

    def entry(uc, address, size, unused):
        obj, report, frame = (uc.reg_read(getattr(arm, 'UC_ARM64_REG_X'+str(i))) for i in range(3))
        read = lambda ptr, fmt: r.read(ptr, fmt)[0]
        store = TrackerStore()
        record = bytearray(uc.mem_read(obj, 0x1f0))
        record[0x110:0x140] = bytes(48)
        store.records[0] = bytes(record)
        store.histories[0] = history(obj)
        input_count = len(store.histories[0])
        profile = profile_from_native(r, obj, report, frame)
        kalman_frame = frame_from_native(r, frame, profile.kalman)
        managers = read(0xd2e270, '<Q')
        manager = read(managers+read(obj+0x198, '<I')*8, '<Q')
        context = TrackerUpdateFrame(kalman_frame['interval'], kalman_frame['source'],
            read(frame+3, '<B'), read(frame+2, '<B'), read(frame+0x2b, '<B'),
            read(manager+0x488+0x2eaf, '<B'), kalman_frame['thresholds'], kalman_frame['snrs'], kalman_frame['count'])
        incoming, reason = update_track(store, 0, bytes(uc.mem_read(report, 52)), profile=profile, frame=context)
        def returned(uc, address, size, unused):
            uc.hook_del(handle)
            actual = bytearray(uc.mem_read(obj, 0x1f0))
            actual[0x110:0x140] = bytes(48)
            expected = store.records[0]
            assert bytes(actual) == expected, ('track', stats['calls'], [(hex(i), a, b) for i, (a, b) in enumerate(zip(actual, expected)) if a != b][:12])
            assert bytes(uc.mem_read(report, 52)) == incoming
            assert history(obj) == store.histories[0]
            stats['calls'] += 1
            stats['reasons'][reason] += 1
            stats['input_samples'] += input_count
            stats['output_samples'] += len(store.histories[0])
        ret = uc.reg_read(arm.UC_ARM64_REG_LR)
        handle = uc.hook_add(UC_HOOK_CODE, returned, begin=ret, end=ret)
    r.uc.hook_add(UC_HOOK_CODE, entry, begin=0x5c73e0, end=0x5c73e0)
    return stats

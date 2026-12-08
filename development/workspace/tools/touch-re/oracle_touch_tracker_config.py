"""Private configuration adapter for owned tracker orchestration."""
from touch_tracker_store import TrackerInitializationProfile
from touch_tracker_reports import TrackerReportProfile
from touch_tracker_post import TrackerPostProfile


def admission(r, obj, source, kind):
    read = lambda ptr, fmt: r.read(ptr, fmt)[0]
    small, matching = read(0xd2e3c8, '<Q'), read(0xd2e3d0, '<Q')
    topology = read(obj+0x20+0x198, '<I')
    manager = read(read(0xd2e270, '<Q')+topology*8, '<Q')
    cfg = read(obj+0x26e8, '<Q')
    return dict(profile=TrackerInitializationProfile(read(matching+0x56, '<B'),
        (read(small+4, '<B'), read(small+7, '<B'))), source=source, kind=kind,
        config_byte=read(obj+0x2719, '<B'), irregular=read(manager+0x488+0x2eaf, '<B'),
        margin=read(obj+0x26f0, '<f'), bounds=r.read(cfg+0x18, '<2f'), blocked=r.read(obj+0x2708, '<2B'))


def closure(r, obj, track, frame):
    read = lambda ptr, fmt: r.read(ptr, fmt)[0]
    source = read(frame, '<B')
    small, matching, prediction, fast = (read(ptr, '<Q') for ptr in (0xd2e3c8, 0xd2e3d0, 0xd2e3f8, 0xd2e418))
    bounds = read(track+0x1a0, '<Q')
    return dict(config=dict(width=read(bounds+0x18, '<f'), height=read(bounds+0x1c, '<f'),
        high_noise=read(0xd2e3c0, '<B'), small_limit=read(small+(5 if source == 0 else 8), '<B'),
        noise_limit=read(prediction+12, '<B'), fast_threshold=read(fast+4, '<f'),
        fast_limit=read(fast+8, '<B'), radius_step=read(matching+0x48, '<f')),
        frame=dict(source=source, noise=read(frame+0x28, '<B'), delta=read(frame+0x24, '<f')),
        previous_source=read(r.symbol('_ZZN25TouchProcessingSharedData8InstanceEvE8instance')+0x20, '<I'))


def post_profile(r, obj):
    read = lambda ptr, fmt: r.read(ptr, fmt)[0]
    bounds, regions, geometries = [], [], []
    for i in range(20):
        ptr = obj+0x20+i*0x1f0
        config, region = read(ptr+0x1a0, '<Q'), read(ptr+0x1b8, '<Q')
        bounds.append(r.read(config+0x18, '<2f'))
        regions.append(r.read(region, '<5B') if region else None)
        geometries.append(r.read(config, '<6I'))
    config = read(obj+0x26e8, '<Q')
    report_profile = TrackerReportProfile(r.read(config+0x38, '<2f'), r.read(config+0x40, '<2f'),
        bool(read(config+0x74, '<B')), read(obj+0x271a, '<B'), bool(read(config+0x76, '<B')),
        read(obj+0x270c, '<I'), read(obj+0x2710, '<I'), r.read(config, '<6I'), read(obj+0x2714, '<f'))
    prediction = read(0xd2e3f0, '<Q')
    return TrackerPostProfile(report_profile, *r.read(prediction+0x24, '<2f'),
                              tuple(bounds), tuple(regions), tuple(geometries))



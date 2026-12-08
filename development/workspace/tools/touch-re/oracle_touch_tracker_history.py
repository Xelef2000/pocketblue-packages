"""Complete history-preparation oracle, with owned raw-coordinate queues."""
from collections import Counter
from unicorn import UC_HOOK_CODE, arm64_const as arm
from touch_tracker_store import TrackerStore
from touch_tracker_history import TrackerHistoryProfile, prepare_history


def install(r):
    stats = dict(calls=0, input_samples=0, output_samples=0, routes=Counter())

    def history(obj):
        mapping = r.read(obj+0x118, '<Q')[0]
        start, count = r.read(obj+0x130, '<2Q')
        assert count <= 4096
        return [bytes(r.uc.mem_read(r.read(mapping+(i//512)*8, '<Q')[0]+(i % 512)*8, 8))
                for i in range(start, start+count)]

    def entry(uc, address, size, unused):
        obj, frame = (uc.reg_read(getattr(arm, 'UC_ARM64_REG_X'+str(i))) for i in range(2))
        read = lambda ptr, fmt: r.read(ptr, fmt)[0]
        store = TrackerStore()
        record = bytearray(uc.mem_read(obj, 0x1f0))
        record[0x110:0x140] = bytes(48)
        store.records[0] = bytes(record)
        store.histories[0] = history(obj)
        input_count = len(store.histories[0])
        cfg, jitter, bounds = read(0xd2e3f0, '<Q'), read(0xd2e3d8, '<Q'), read(obj+0x1a0, '<Q')
        profile = TrackerHistoryProfile(r.read(bounds+0x18, '<2f'), r.read(cfg+4, '<3f'),
            read(cfg+0x20, '<f'), r.read(cfg+0x14, '<2f'), r.read(jitter+0x1c, '<2f'))
        managers = read(0xd2e270, '<Q')
        manager = read(managers+read(obj+0x198, '<I')*8, '<Q')
        route = prepare_history(store, 0, profile=profile, source=read(frame, '<B'),
            frame_flag=read(frame+3, '<B'), irregular=read(manager+0x488+0x2eaf, '<B'))

        def returned(uc, address, size, unused):
            uc.hook_del(handle)
            actual = bytearray(uc.mem_read(obj, 0x1f0))
            actual[0x110:0x140] = bytes(48)
            assert bytes(actual) == store.records[0]
            assert history(obj) == store.histories[0]
            stats['calls'] += 1
            stats['input_samples'] += input_count
            stats['output_samples'] += len(store.histories[0])
            stats['routes'][route] += 1
        ret = uc.reg_read(arm.UC_ARM64_REG_LR)
        handle = uc.hook_add(UC_HOOK_CODE, returned, begin=ret, end=ret)
    r.uc.hook_add(UC_HOOK_CODE, entry, begin=0x5c89dc, end=0x5c89dc)
    return stats

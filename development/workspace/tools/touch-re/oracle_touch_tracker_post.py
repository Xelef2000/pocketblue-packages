"""Complete owned tracker postprocessing audit with explicit native entry state."""
from unicorn import UC_HOOK_CODE, arm64_const as arm
from touch_tracker_store import TrackerStore
from touch_tracker_reports import TrackerReportProfile, TrackerReports
from touch_tracker_post import TrackerPostProfile, process_tracker_post


def install(r):
    stats = dict(calls=0, reports=0, feedback_events=0, history_inputs=0)

    def history(obj):
        mapping = r.read(obj+0x118, '<Q')[0]
        start, count = r.read(obj+0x130, '<2Q')
        assert count <= 4096
        return [bytes(r.uc.mem_read(r.read(mapping+(i//512)*8, '<Q')[0]+(i % 512)*8, 8))
                for i in range(start, start+count)]

    def entry(uc, address, size, unused):
        obj, frame = (uc.reg_read(getattr(arm, 'UC_ARM64_REG_X'+str(i))) for i in range(2))
        read = lambda ptr, fmt: r.read(ptr, fmt)[0]
        base = obj+0x20
        store = TrackerStore()
        store.active = read(obj+0x10, '<B')
        bounds, regions, geometries = [], [], []
        for i in range(20):
            ptr = base+i*0x1f0
            record = bytearray(uc.mem_read(ptr, 0x1f0))
            record[0x110:0x140] = bytes(48)
            store.records[i] = bytes(record)
            store.histories[i] = history(ptr)
            config = read(ptr+0x1a0, '<Q')
            region = read(ptr+0x1b8, '<Q')
            bounds.append(r.read(config+0x18, '<2f'))
            regions.append(r.read(region, '<5B') if region else None)
            geometries.append(r.read(config, '<6I'))
        node = read(obj, '<Q')
        while node:
            index, remainder = divmod(node-base, 0x1f0)
            assert remainder == 0 and 0 <= index < 20 and index not in store.order
            store.order.append(index)
            node = read(node+0x190, '<Q')
        config = read(obj+0x26e8, '<Q')
        report_profile = TrackerReportProfile(r.read(config+0x38, '<2f'), r.read(config+0x40, '<2f'),
            bool(read(config+0x74, '<B')), read(obj+0x271a, '<B'), bool(read(config+0x76, '<B')),
            read(obj+0x270c, '<I'), read(obj+0x2710, '<I'), r.read(config, '<6I'), read(obj+0x2714, '<f'))
        prediction = read(0xd2e3f0, '<Q')
        profile = TrackerPostProfile(report_profile, *r.read(prediction+0x24, '<2f'), tuple(bounds), tuple(regions), tuple(geometries))
        output = read(frame+8, '<Q')
        report_ptr, counter_ptr = r.read(output, '<2Q')
        reports = TrackerReports()
        reports.data[:] = uc.mem_read(report_ptr, len(reports.data))
        reports.gaps = list(r.read(counter_ptr, '<5I'))
        shared = r.symbol('_ZZN25TouchProcessingSharedData8InstanceEvE8instance')
        before_feedback = r.read(shared+0x1c, '<2B')
        input_count = sum(map(len, store.histories))
        feedback = process_tracker_post(store, reports, profile=profile, sequence=read(frame+0x2c, '<H'),
            previous_source=read(shared+0x20, '<I'), current_source=read(shared+0x24, '<I'),
            forward_source=read(obj+0x2718, '<B'))

        def returned(uc, address, size, unused):
            uc.hook_del(handle)
            for i in range(20):
                ptr = base+i*0x1f0
                actual = bytearray(uc.mem_read(ptr, 0x1f0))
                actual[0x110:0x140] = bytes(48)
                assert bytes(actual) == store.records[i], ('track', stats['calls'], i)
                assert history(ptr) == store.histories[i], ('history', stats['calls'], i)
            assert read(obj+0x10, '<B') == store.active
            assert bytes(uc.mem_read(report_ptr, len(reports.data))) == bytes(reports.data), ('reports', stats['calls'])
            assert r.read(counter_ptr, '<5I') == tuple(reports.gaps)
            assert r.read(shared+0x1c, '<2B') == (before_feedback if feedback is None else (1, feedback))
            stats['calls'] += 1
            stats['reports'] += reports.count
            stats['feedback_events'] += feedback is not None
            stats['history_inputs'] += input_count
        ret = uc.reg_read(arm.UC_ARM64_REG_LR)
        handle = uc.hook_add(UC_HOOK_CODE, returned, begin=ret, end=ret)
    r.uc.hook_add(UC_HOOK_CODE, entry, begin=0x5c6764, end=0x5c6764)
    return stats

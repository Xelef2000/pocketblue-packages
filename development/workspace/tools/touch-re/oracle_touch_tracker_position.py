"""Read-only complete position/history application audit on native entry state."""
from collections import Counter
from unicorn import UC_HOOK_CODE, arm64_const as arm
from touch_tracker_store import TrackerStore
from touch_tracker_position import fix_position


def install(r):
    stats = dict(calls=0, closed=0, history_inputs=0, history_outputs=0, routes=Counter())

    def history(obj):
        mapping = r.read(obj+0x118, '<Q')[0]
        start, count = r.read(obj+0x130, '<2Q')
        assert count <= 4096
        values = []
        for i in range(start, start+count):
            block = r.read(mapping+(i//512)*8, '<Q')[0]
            values.append(bytes(r.uc.mem_read(block+(i % 512)*8, 8)))
        return values

    def entry(uc, address, size, unused):
        obj, flag, source = (uc.reg_read(getattr(arm, 'UC_ARM64_REG_X'+str(i))) for i in range(3))
        store = TrackerStore()
        record = bytearray(uc.mem_read(obj, 0x1f0))
        record[0x110:0x140] = bytes(48)
        store.records[0] = bytes(record)
        store.histories[0] = history(obj)
        input_count = len(store.histories[0])
        cfg = r.read(0xd2e3f0, '<Q')[0]
        bounds = r.read(obj+0x1a0, '<Q')[0]
        region = r.read(obj+0x1b8, '<Q')[0]
        shared = r.symbol('_ZZN25TouchProcessingSharedData8InstanceEvE8instance')
        closed, route = fix_position(store, 0, bounds=r.read(bounds+0x18, '<2f'),
            margin=r.read(cfg+0x24, '<f')[0], movement_threshold=r.read(cfg+0x28, '<f')[0],
            source=source & 255, previous_source=r.read(shared+0x20, '<I')[0],
            virtual_region=r.read(region, '<5B') if region else None)

        def returned(uc, address, size, unused):
            uc.hook_del(handle)
            actual = bytearray(uc.mem_read(obj, 0x1f0))
            actual[0x110:0x140] = bytes(48)
            assert bytes(actual) == store.records[0], ('track', stats['calls'], route)
            assert r.read(flag, '<B')[0] == closed
            assert history(obj) == store.histories[0]
            stats['calls'] += 1
            stats['closed'] += closed
            stats['history_inputs'] += input_count
            stats['history_outputs'] += len(store.histories[0])
            stats['routes'][route] += 1
        ret = uc.reg_read(arm.UC_ARM64_REG_LR)
        handle = uc.hook_add(UC_HOOK_CODE, returned, begin=ret, end=ret)
    r.uc.hook_add(UC_HOOK_CODE, entry, begin=0x5caa9c, end=0x5caa9c)
    return stats

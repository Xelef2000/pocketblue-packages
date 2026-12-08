"""Read-only complete tracker admission audit with explicit entry state."""
import struct
from unicorn import UC_HOOK_CODE, arm64_const as arm
from touch_tracker_store import TrackerStore, TrackerInitializationProfile


def install(r):
    stats = dict(calls=0, opened=0, reasons={})

    def entry(uc, address, size, unused):
        obj, report, source, kind = (uc.reg_read(getattr(arm, 'UC_ARM64_REG_X'+str(i))) for i in range(4))
        read = lambda offset, fmt: r.read(offset, fmt)[0]
        store = TrackerStore()
        base = obj+0x20
        for i in range(20):
            record = bytearray(uc.mem_read(base+i*0x1f0, 0x1f0))
            length = struct.unpack_from('<Q', record, 0x138)[0]
            assert length <= 4096, 'Unexpected history size'
            store.histories[i] = [None]*length
            record[0x110:0x140] = bytes(48)
            record[0x190:0x198] = bytes(8)
            store.records[i] = bytes(record)
        node = read(obj, '<Q')
        while node:
            assert len(store.order) < 20
            index, remainder = divmod(node-base, 0x1f0)
            assert remainder == 0 and 0 <= index < 20 and index not in store.order
            store.order.append(index)
            node = read(node+0x190, '<Q')
        store.active, store.opened = r.read(obj+0x10, '<2B')
        store.identifier = read(obj+0x1a, '<H')
        small = read(0xd2e3c8, '<Q')
        matching = read(0xd2e3d0, '<Q')
        profile = TrackerInitializationProfile(read(matching+0x56, '<B'),
            (read(small+4, '<B'), read(small+7, '<B')))
        # Manager lookup is per admitted track; all slots in this array share its topology.
        topology = read(base+0x198, '<I')
        managers = read(r.symbol('_ZN17ProjectTuningMngr25mppProjectTuningMngrArrayE'), '<Q')
        manager = read(managers+topology*8, '<Q')
        cfg = read(obj+0x26e8, '<Q')
        expected_report, slot, reason = store.open(bytes(uc.mem_read(report, 52)),
            profile=profile, source=source & 255, kind=kind & 255,
            config_byte=read(obj+0x2719, '<B'), irregular=read(manager+0x488+0x2eaf, '<B'),
            margin=read(obj+0x26f0, '<f'), bounds=r.read(cfg+0x18, '<2f'), blocked=r.read(obj+0x2708, '<2B'))

        def returned(uc, address, size, unused):
            uc.hook_del(handle)
            assert bytes(uc.mem_read(report, 52)) == expected_report
            assert r.read(obj+0x10, '<2B') == (store.active, store.opened)
            assert read(obj+0x1a, '<H') == store.identifier
            for i in range(20):
                actual = bytearray(uc.mem_read(base+i*0x1f0, 0x1f0))
                assert struct.unpack_from('<Q', actual, 0x138)[0] == len(store.histories[i])
                actual[0x110:0x140] = bytes(48)
                actual[0x190:0x198] = bytes(8)
                assert bytes(actual) == store.records[i], ('track', stats['calls'], i)
            node = read(obj, '<Q')
            for i in store.order:
                assert node == base+i*0x1f0
                node = read(node+0x190, '<Q')
            assert node == 0
            stats['calls'] += 1
            stats['opened'] += slot is not None
            stats['reasons'][reason] = stats['reasons'].get(reason, 0)+1
        ret = uc.reg_read(arm.UC_ARM64_REG_LR)
        handle = uc.hook_add(UC_HOOK_CODE, returned, begin=ret, end=ret)
    r.uc.hook_add(UC_HOOK_CODE, entry, begin=0x5c5ed0, end=0x5c5ed0)
    return stats

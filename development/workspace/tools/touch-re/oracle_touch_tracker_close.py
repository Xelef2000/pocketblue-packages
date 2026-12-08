"""Read-only complete tracker-array closure audit with native entry snapshots."""
from collections import Counter
import struct
from unicorn import UC_HOOK_CODE, arm64_const as arm
from touch_tracker_store import TrackerStore
from touch_tracker_close import close_tracks


def install(r):
    stats = dict(calls=0, closed=0, reasons=Counter())

    def entry(uc, address, size, unused):
        obj, frame, inputs = (uc.reg_read(getattr(arm, 'UC_ARM64_REG_X'+str(i))) for i in range(3))
        read = lambda ptr, fmt: r.read(ptr, fmt)[0]
        store = TrackerStore()
        base = obj+0x20
        store.records = [bytes(uc.mem_read(base+i*0x1f0, 0x1f0)) for i in range(20)]
        for i, record in enumerate(store.records):
            length = struct.unpack_from('<Q', record, 0x138)[0]
            assert length <= 4096
            store.histories[i] = [None]*length
        store.active = old_active = read(obj+0x10, '<B')
        node = read(obj, '<Q')
        while node:
            index, remainder = divmod(node-base, 0x1f0)
            assert remainder == 0 and 0 <= index < 20 and index not in store.order
            store.order.append(index)
            node = read(node+0x190, '<Q')
        source = read(frame, '<B')
        small, matching, prediction, fast = (read(ptr, '<Q') for ptr in (0xd2e3c8, 0xd2e3d0, 0xd2e3f8, 0xd2e418))
        bounds = read(base+0x1a0, '<Q')
        config = dict(width=read(bounds+0x18, '<f'), height=read(bounds+0x1c, '<f'),
            high_noise=read(0xd2e3c0, '<B'), small_limit=read(small+(5 if source == 0 else 8), '<B'),
            noise_limit=read(prediction+12, '<B'), fast_threshold=read(fast+4, '<f'),
            fast_limit=read(fast+8, '<B'), radius_step=read(matching+0x48, '<f'))
        shared = r.symbol('_ZZN25TouchProcessingSharedData8InstanceEvE8instance')
        topology = read(obj+0x270c, '<I')
        managers = read(r.symbol('_ZN17ProjectTuningMngr25mppProjectTuningMngrArrayE'), '<Q')
        manager = read(managers+topology*8, '<Q')
        reasons = close_tracks(store, config=config,
            frame=dict(source=source, noise=read(frame+0x28, '<B'), delta=read(frame+0x24, '<f')),
            carried=read(inputs+0x10, '<B'), irregular_count=read(manager+0x488+0x2eaf, '<B'),
            previous_source=read(shared+0x20, '<I'), array_delta=read(obj+0x14, '<f'),
            array_radius_step=read(read(obj+0x26f8, '<Q')+0x48, '<f'))

        def returned(uc, address, size, unused):
            uc.hook_del(handle)
            assert read(obj+0x10, '<B') == store.active
            assert bytes(uc.mem_read(base, 20*0x1f0)) == b''.join(store.records), ('tracks', stats['calls'])
            stats['calls'] += 1
            stats['closed'] += (old_active-store.active) & 255
            stats['reasons'].update(reasons)
        ret = uc.reg_read(arm.UC_ARM64_REG_LR)
        handle = uc.hook_add(UC_HOOK_CODE, returned, begin=ret, end=ret)
    r.uc.hook_add(UC_HOOK_CODE, entry, begin=0x5c585c, end=0x5c585c)
    return stats

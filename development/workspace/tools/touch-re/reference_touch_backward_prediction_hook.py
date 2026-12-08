"""Backward history bridge; native deque growth and block reclamation remain."""
from unicorn import UC_HOOK_CODE, arm64_const as arm
from touch_backward_prediction import history_action, history_slot, consumed_history


def slot_address(r, map_begin, index):
    block, offset = history_slot(index)
    return r.read(map_begin + block * 8, '<Q')[0] + offset


def install_reference_touch_backward_prediction(r):
    stats = dict(calls=0, empty=0, append=0, pop=0, capacity_checks=0,
                 growth=0, reclaim=0, finished=0)

    def replace(uc, address, size, unused):
        obj = uc.reg_read(arm.UC_ARM64_REG_X19)
        if address == 0x5cae40:
            count = r.read(obj+0x138, '<Q')[0]
            phase, action = history_action(count, r.read(obj+0x10f, '<B')[0],
                                           r.read(obj+0xd4, '<I')[0])
            stats['calls'] += 1
            stats[action] += 1
            if action == 'empty':
                r.write(obj+0x10d, '<B', 3)
                stats['finished'] += 1
                resume = 0x5caf34
            else:
                r.write(obj+0x10f, '<B', phase)
                uc.reg_write(arm.UC_ARM64_REG_X8, count)
                # Keep capacity calculation and allocation in native code.
                resume = 0x5cae64 if action == 'append' else 0x5caec8
        elif address == 0x5cae90:
            stats['growth'] += 1
            return
        elif address == 0x5caea0:
            start, count = r.read(obj+0x130, '<2Q')
            map_begin = r.read(obj+0x118, '<Q')[0]
            target = slot_address(r, map_begin, start+count)
            # Preserve payload bits, including signed zero and NaN payloads.
            r.uc.mem_write(target, bytes(r.uc.mem_read(obj+8, 8)))
            r.write(obj+0x138, '<Q', count+1)
            uc.reg_write(arm.UC_ARM64_REG_X8, count+1)
            stats['capacity_checks'] += 1
            resume = 0x5caec8
        elif address == 0x5caec8:
            start, count = r.read(obj+0x130, '<2Q')
            map_begin = r.read(obj+0x118, '<Q')[0]
            source = slot_address(r, map_begin, start)
            r.uc.mem_write(obj+8, bytes(r.uc.mem_read(source, 8)))
            start, count, reclaim = consumed_history(start, count)
            r.write(obj+0x130, '<2Q', start, count)
            uc.reg_write(arm.UC_ARM64_REG_X8, count)
            uc.reg_write(arm.UC_ARM64_REG_X9, map_begin)
            stats['reclaim'] += int(reclaim)
            resume = 0x5caf08 if reclaim else 0x5caf28
        else:
            if r.read(obj+0x138, '<Q')[0] == 0:
                r.write(obj+0x10d, '<B', 3)
                stats['finished'] += 1
            resume = 0x5caf34
        uc.reg_write(arm.UC_ARM64_REG_PC, resume)

    for address in (0x5cae40, 0x5cae90, 0x5caea0, 0x5caec8, 0x5caf28):
        r.uc.hook_add(UC_HOOK_CODE, replace, begin=address, end=address)
    return stats

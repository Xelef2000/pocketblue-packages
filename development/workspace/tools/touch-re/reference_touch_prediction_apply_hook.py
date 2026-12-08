"""Pinned application bridges; native call orchestration and singleton guards remain."""
from unicorn import UC_HOOK_CODE, arm64_const as arm
from touch_prediction_apply import prediction_route, hold_virtual, rejected_candidate
from touch_track_lifecycle import set_status
from reference_touch_track_lifecycle_hook import read_state, write_state, previous_source


def install_reference_touch_prediction_apply(r):
    stats = dict(calls=0, routes={}, accepted=0, status_changes=0, rejected=0,
                 virtual_checks=0, virtual_holds=0, pending_holds=0)

    def replace(uc, address, size, unused):
        obj = uc.reg_read(arm.UC_ARM64_REG_X19)
        flag = uc.reg_read(arm.UC_ARM64_REG_X20)
        status = r.read(obj+0xd4, '<I')[0]
        if address == 0x5caac4:
            r.write(flag, '<B', 0)
            r.uc.mem_write(obj+8, bytes(r.uc.mem_read(obj, 8)))
            route = prediction_route(status, r.read(obj+0x10d, '<B')[0],
                                     r.read(obj+0x154, '<B')[0], r.read(obj+0x148, '<B')[0])
            stats['calls'] += 1
            stats['routes'][route] = stats['routes'].get(route, 0)+1
            if route == 'virtual':
                r.write(obj+0x148, '<B', 0)
            resume = dict(backward=0x5cacb4, idle=0x5cacbc,
                          virtual=0x5cab14, forward=0x5cab58)[route]
        elif address == 0x5cac24:
            candidate = bytes(r.uc.mem_read(uc.reg_read(arm.UC_ARM64_REG_X29)-16, 8))
            r.uc.mem_write(obj, candidate)
            r.uc.mem_write(obj+8, candidate)
            r.write(obj+0x148, '<B', 1)
            stats['accepted'] += 1
            if status != 5:
                write_state(r, obj, set_status(read_state(r, obj), 5, previous_source(r)))
                r.write(flag, '<B', 1)
                stats['status_changes'] += 1
            resume = 0x5cacbc
        elif address == 0x5cac64:
            old_pending = r.read(obj+0xd8, '<B')[0]
            pending, held, check = rejected_candidate(status, old_pending, r.read(obj+0x148, '<B')[0])
            r.write(obj+0xd8, '<B', pending)
            r.write(obj+0x148, '<B', held)
            stats['rejected'] += 1
            stats['pending_holds'] += int(check and old_pending == 1)
            resume = 0x5cac84 if check else 0x5cacbc
        else:
            region = r.read(obj+0x1b8, '<Q')[0]
            hold = hold_virtual(r.read(obj+0x40, '<2f'),
                                r.read(region, '<5B') if region else None,
                                r.read(obj+0x14c, '<I')[0])
            if hold:
                r.write(obj+0x148, '<B', 1)
            stats['virtual_checks'] += 1
            stats['virtual_holds'] += int(hold)
            resume = 0x5cacbc
        uc.reg_write(arm.UC_ARM64_REG_PC, resume)

    for address in (0x5caac4, 0x5cac24, 0x5cac64, 0x5cab24):
        r.uc.hook_add(UC_HOOK_CODE, replace, begin=address, end=address)
    return stats

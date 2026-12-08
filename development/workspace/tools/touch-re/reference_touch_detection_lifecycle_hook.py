"""Detection lifecycle helpers; verbose status logging falls back to native."""
from unicorn import UC_HOOK_CODE, arm64_const as arm
from touch_detection_lifecycle import change_status, update_counters


def install_reference_touch_detection_lifecycle(r):
    stats = dict(status=0, counters=0, types=0, native_logging=0)
    def bridge(uc, address, size, unused):
        obj, track, value = (uc.reg_read(reg) for reg in
                            (arm.UC_ARM64_REG_X0, arm.UC_ARM64_REG_X1, arm.UC_ARM64_REG_X2))
        value &= 0xffffffff
        if address == 0x5e119c:
            if r.read(r.symbol('g_EosTraceLoggingSeverity'), '<i')[0] > 2:
                stats['native_logging'] += 1
                return
            state, active, allocated = change_status(r.read(track+0x3c, '<I')[0], value,
                                                     *r.read(obj+0x16520, '<2B'))
            r.write(track+0x3c, '<I', state)
            r.write(obj+0x16520, '<2B', active, allocated)
            stats['status'] += 1
        else:
            index = r.read(track+0x259, '<B')[0]
            slot = track+index*0x30+0x78
            if address == 0x5db158:
                r.write(slot, '<I', value)
                stats['types'] += 1
            else:
                first, second, consecutive = update_counters(r.read(slot, '<I')[0],
                    *r.read(track+0x250, '<2H'), r.read(track+0x34, '<H')[0], value&255)
                r.write(track+0x250, '<2H', first, second)
                r.write(track+0x34, '<H', consecutive)
                stats['counters'] += 1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))
    for address in (0x5e119c, 0x5e2758, 0x5db158):
        r.uc.hook_add(UC_HOOK_CODE, bridge, begin=address, end=address)
    return stats

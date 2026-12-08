"""Detection update replacement; final force-OTFC policy callback remains native."""
from unicorn import UC_HOOK_CODE, arm64_const as arm
from touch_detection_track_update import update_track


def install_reference_touch_detection_track_update(r):
    stats = dict(calls=0, paths={})
    def bridge(uc, address, size, unused):
        obj, track, blob = (uc.reg_read(reg) for reg in
                           (arm.UC_ARM64_REG_X0, arm.UC_ARM64_REG_X1, arm.UC_ARM64_REG_X2))
        data = bytes(uc.mem_read(track, 0x25c))
        # The smoothing configuration is accessed only when smoothing is needed.
        weight = 0.
        b = bytes(uc.mem_read(blob, 0xb0))
        if (b[0x49] == 0 or data[0x258] == 0) and r.read(track+0x252, '<H')[0]:
            weight = r.read(r.read(obj+0x19600, '<Q')[0], '<f')[0]
        result, path = update_track(data, b, r.read(obj+0xf3de, '<B')[0], weight,
                                   r.read(r.read(obj+0x16538, '<Q')[0]+8, '<B')[0])
        uc.mem_write(track, result)
        stats['calls'] += 1
        stats['paths'][path] = stats['paths'].get(path, 0)+1
        uc.reg_write(arm.UC_ARM64_REG_PC, 0xc2a920)
    r.uc.hook_add(UC_HOOK_CODE, bridge, begin=0x5e7a28, end=0x5e7a28)
    return stats

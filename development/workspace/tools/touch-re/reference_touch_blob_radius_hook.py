"""Private ABI bridge replacing active blob-radius estimation, not blob finding."""
from unicorn import UC_HOOK_CODE, arm64_const as arm
from touch_blob_radius import blob_radius


def install_reference_touch_blob_radius(runtime):
    stats = {'calls': 0, 'border_codes': {}, 'forced': 0}

    def replace(uc, address, size, unused):
        obj, heat, blob = (uc.reg_read(reg) for reg in
                           (arm.UC_ARM64_REG_X0, arm.UC_ARM64_REG_X1, arm.UC_ARM64_REG_X2))
        bounds = runtime.read(blob+0x30, '<4H')
        xmin, ymin, xmax, ymax = bounds
        if not (0 <= xmin <= xmax < 288 and 0 <= ymin <= ymax < 288):
            raise ValueError('Unsupported blob bounds')
        border = runtime.read(blob+0x44, '<I')[0]
        forced = runtime.read(blob+0x4b, '<B')[0]
        # No need to read an image or configuration on native preserve/fallback paths.
        matrix, weights, pitches, gain = (), (), (), 0.
        if border < 5:
            matrix = [bytes(runtime.uc.mem_read(heat+y*288+xmin, xmax-xmin+1))
                      for y in range(ymin, ymax+1)]
            weights = runtime.read(obj+0xc590, '<256f')
            pitches = runtime.read(obj+0x165d0, '<2f')
            cfg = runtime.read(obj+0x19600, '<Q')[0]
            gain = runtime.read(cfg+4, '<f')[0]
        result = blob_radius(runtime.read(blob+0x2c, '<f')[0], border, forced,
                             matrix, (0, 0, xmax-xmin, ymax-ymin), weights, pitches, gain)
        runtime.write(blob+0x2c, '<f', result)
        stats['calls'] += 1
        stats['border_codes'][border] = stats['border_codes'].get(border, 0)+1
        stats['forced'] += int(forced == 1)
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    runtime.uc.hook_add(UC_HOOK_CODE, replace, begin=0x5dbca4, end=0x5dbca4)
    return stats

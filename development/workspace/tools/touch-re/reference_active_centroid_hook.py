"""Private replay bridge for the complete bounded active centroid stage."""
from unicorn import UC_HOOK_CODE, arm64_const as arm
from pen_active_centroid import active_centroids


def install_reference_active_centroids(runtime):
    stats = {'calls': 0, 'tail_calls': 0, 'three_sample_calls': 0}

    def replace(uc, address, size, unused):
        obj, output, centres, alternate, enabled, process, vendor = (
            uc.reg_read(arm.UC_ARM64_REG_X0 + i) for i in range(7))
        tail = bool(vendor and runtime.read(vendor + 6, '<B')[0] and
                    enabled & 1 and process & 255 in (0, 5))
        data = obj + (0x1f8 if alternate & 1 else 0x168)
        powers = (0., 0.)
        if not tail:
            config = runtime.read(obj + 0x10, '<Q')[0]
            index = runtime.read(obj + 0xf0, '<I')[0]
            if index > 255:
                raise ValueError('Unbounded centroid coefficient selector')
            powers = runtime.read(config + index * 8 + 0x118, '<2f')
        result = active_centroids(
            (runtime.read(data, '<9I'), runtime.read(data + 0x24, '<9I')),
            runtime.read(centres, '<2b'), runtime.read(obj + 0xd2c, '<2B'), powers, tail)
        runtime.write(output, '<2d', *result)
        stats['calls'] += 1
        stats['tail_calls' if tail else 'three_sample_calls'] += 1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    runtime.uc.hook_add(UC_HOOK_CODE, replace, begin=0x66ccd4, end=0x66ccd4)
    return stats

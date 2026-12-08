"""Exact-build private bridge; region lookup table is supplied from stock state."""
from unicorn import UC_HOOK_CODE, arm64_const as arm
from pen_border import antenna_near_border


def classify_border(runtime, obj, axis, antenna, margin, stats=None):
    count = runtime.read(obj + 0x240, '<I')[0]
    if not 1 <= count <= 32:
        raise ValueError('Unverified border region count')
    pointer = runtime.read(obj + 0x248, '<Q')[0]
    regions = [runtime.read(pointer + i*8 + 4, '<4B') for i in range(count)]
    stitched = runtime.read(obj + 0x254, '<I')[0]
    lookup = ()
    if axis == 1 and stitched == 1 and antenna > regions[0][3] and count >= 2:
        counts = runtime.read(0xc2e258, '<Q')[0]
        length = runtime.read(counts + 2, '<H')[0]
        if length > 256:
            raise ValueError('Unbounded antenna lookup')
        tables = runtime.read(0xc2e970, '<Q')[0]
        table = runtime.read(tables + 8, '<Q')[0]
        lookup = bytes(runtime.uc.mem_read(table, length)) if length else ()
        if stats is not None:
            stats['stitched_lookup'] += 1
    return antenna_near_border(axis, antenna, margin, regions, stitched,
                               lookup, runtime.read(obj + 0xb6e, '<2B'),
                               runtime.read(obj + 0xb70, '<B')[0])


def install_reference_border(runtime):
    stats = {'calls': 0, 'near': 0, 'invalid_region': 0, 'stitched_lookup': 0}

    def replace(uc, address, size, unused):
        obj, axis, antenna, margin, output = (
            uc.reg_read(reg) for reg in (arm.UC_ARM64_REG_X0, arm.UC_ARM64_REG_X1,
                                         arm.UC_ARM64_REG_X2, arm.UC_ARM64_REG_X3,
                                         arm.UC_ARM64_REG_X4))
        axis &= 0xffffffff
        antenna &= 255
        margin &= 255
        near, border = classify_border(runtime, obj, axis, antenna, margin, stats)
        if output and border is not None:
            runtime.write(output, '<I', border)
        uc.reg_write(arm.UC_ARM64_REG_X0, int(near))
        stats['calls'] += 1
        stats['near'] += int(near)
        stats['invalid_region'] += int(border is None)
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    runtime.uc.hook_add(UC_HOOK_CODE, replace, begin=0x6725fc, end=0x6725fc)
    return stats

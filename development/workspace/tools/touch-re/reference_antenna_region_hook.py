"""Private adapter for pinned global antenna topology tables."""
from unicorn import UC_HOOK_CODE, arm64_const as arm

from pen_antenna_region import region_index


def install_reference_antenna_region(runtime):
    stats = {'calls': 0, 'outside': 0}

    def replace(uc, address, size, unused):
        axis = uc.reg_read(arm.UC_ARM64_REG_X0) & 255
        antenna = uc.reg_read(arm.UC_ARM64_REG_X1) & 255
        counts = runtime.read(runtime.read(0xc2e258, '<Q')[0], '<2H')
        if any(n > 256 for n in counts):
            raise ValueError('Unverified antenna topology size')
        pointers = runtime.read(runtime.read(0xc2e970, '<Q')[0], '<2Q')
        tables = [list(runtime.uc.mem_read(ptr, count)) if count else []
                  for ptr, count in zip(pointers, counts)]
        result = region_index(axis, antenna, counts, tables)
        stats['calls'] += 1
        stats['outside'] += antenna >= counts[axis]
        uc.reg_write(arm.UC_ARM64_REG_X0, result)
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    runtime.uc.hook_add(UC_HOOK_CODE, replace, begin=0x68633c, end=0x68633c)
    return stats

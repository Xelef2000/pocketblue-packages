"""Private adapter for the post-gate physical-boundary resolution block."""
from unicorn import UC_HOOK_CODE, arm64_const as arm

from pen_antenna_region import region_index
from pen_edge_bounds import resolve_bounds


def install_reference_edge_bounds(runtime, before_gate=False):
    stats = {'calls': 0, 'region_lookups': 0, 'invalid_regions': 0}

    def replace(uc, address, size, unused):
        axis = uc.reg_read(arm.UC_ARM64_REG_X9 if before_gate else arm.UC_ARM64_REG_X27)
        if axis not in (0, 1):
            raise ValueError('Unverified edge bounds axis')
        antenna = (runtime.read(uc.reg_read(arm.UC_ARM64_REG_X28)+axis, '<B')[0]
                   if before_gate else uc.reg_read(arm.UC_ARM64_REG_W22))
        obj = uc.reg_read(arm.UC_ARM64_REG_X21)
        bounds = runtime.read(obj+0x248, '<Q')[0]
        if not before_gate and uc.reg_read(arm.UC_ARM64_REG_X8) != bounds:
            raise ValueError('Unverified edge bounds entry state')

        def lookup(selected_axis, selected_antenna):
            stats['region_lookups'] += 1
            counts = runtime.read(runtime.read(0xc2e258, '<Q')[0], '<2H')
            if any(n > 256 for n in counts):
                raise ValueError('Unverified topology size')
            pointers = runtime.read(runtime.read(0xc2e970, '<Q')[0], '<2Q')
            tables = [list(runtime.uc.mem_read(ptr, n)) if n else []
                      for ptr, n in zip(pointers, counts)]
            return region_index(selected_axis, selected_antenna, counts, tables)

        result = resolve_bounds(axis, antenna, runtime.read(obj+0x254, '<I')[0],
                                runtime.read(obj+0x240, '<I')[0],
                                runtime.read(bounds+4+axis*2, '<2B'), lookup,
                                lambda region: runtime.read(bounds+region*8+6, '<2B'))
        stats['calls'] += 1
        if before_gate:
            uc.reg_write(arm.UC_ARM64_REG_X27, axis)
            uc.reg_write(arm.UC_ARM64_REG_W22, antenna)
            uc.reg_write(arm.UC_ARM64_REG_X8, bounds)
        if result is None:
            stats['invalid_regions'] += 1
            uc.reg_write(arm.UC_ARM64_REG_PC, 0x673170 if before_gate else 0x6733f4)
        else:
            uc.reg_write(arm.UC_ARM64_REG_W10 if before_gate else arm.UC_ARM64_REG_W11, result[0])
            uc.reg_write(arm.UC_ARM64_REG_W9 if before_gate else arm.UC_ARM64_REG_W12, result[1])
            uc.reg_write(arm.UC_ARM64_REG_PC, 0x672e80 if before_gate else 0x672f28)
        # Both destinations overwrite all other scratch outputs before use.

    entry = 0x672e18 if before_gate else 0x672ecc
    runtime.uc.hook_add(UC_HOOK_CODE, replace, begin=entry, end=entry)
    return stats

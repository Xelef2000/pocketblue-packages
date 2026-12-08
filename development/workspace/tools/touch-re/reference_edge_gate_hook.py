"""Private bridge for the pinned, already-resolved antenna refresh gate."""
from unicorn import UC_HOOK_CODE, arm64_const as arm

from pen_edge_gate import should_refresh


def install_reference_edge_gate(runtime):
    stats = {'calls': 0, 'refresh': 0, 'skip': 0}

    def replace(uc, address, size, unused):
        axis = uc.reg_read(arm.UC_ARM64_REG_X27)
        if axis not in (0, 1):
            raise ValueError('Unverified edge gate axis')
        aux = uc.reg_read(arm.UC_ARM64_REG_X19)
        selected = should_refresh(uc.reg_read(arm.UC_ARM64_REG_W22),
                                  uc.reg_read(arm.UC_ARM64_REG_W10),
                                  uc.reg_read(arm.UC_ARM64_REG_W9),
                                  runtime.read(aux+0xe4c+axis*4, '<I')[0])
        stats['calls'] += 1
        stats['refresh' if selected else 'skip'] += 1
        # Both continuations reload temporary bounds/flags before consuming them.
        uc.reg_write(arm.UC_ARM64_REG_PC, 0x672ecc if selected else 0x672e0c)

    runtime.uc.hook_add(UC_HOOK_CODE, replace, begin=0x672e80, end=0x672e80)
    return stats

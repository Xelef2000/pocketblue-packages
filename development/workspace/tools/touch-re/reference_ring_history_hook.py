"""Private exact-build replay bridge for independent ring-history methods.

Constructors, copy operations and direct caller field accesses stay stock.
"""
import struct
from unicorn import UC_HOOK_CODE, arm64_const as arm
from pen_ring_history import RingHistory


ENTRIES = {0x663768: 'reset', 0x663800: 'use_history',
           0x663810: 'force_centroids', 0x663830: 'get_history',
           0x663868: 'during_corruption', 0x6638a0: 'set_history',
           0x6638e0: 'start', 0x663908: 'valid_history',
           0x663930: 'missing_signal'}


def install_reference_ring_history(runtime):
    stats = {'calls': 0, 'methods': {name: 0 for name in ENTRIES.values()}}

    def replace(uc, address, size, unused):
        obj = uc.reg_read(arm.UC_ARM64_REG_X0)
        state = RingHistory(*runtime.read(obj, '<2dIIB'))
        name = ENTRIES[address]
        if name == 'set_history':
            xy = [struct.unpack('<d', struct.pack('<Q', uc.reg_read(reg)))[0]
                  for reg in (arm.UC_ARM64_REG_D0, arm.UC_ARM64_REG_D1)]
            value = state.set_history(*xy)
        else:
            value = getattr(state, name)()
        runtime.write(obj, '<2dIIB', state.x, state.y,
                      state.remaining, state.recovery, state.force)
        if isinstance(value, bool):
            uc.reg_write(arm.UC_ARM64_REG_X0, int(value))
        # get_history returns the same object pointer already in X0.
        stats['calls'] += 1
        stats['methods'][name] += 1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    for address in ENTRIES:
        runtime.uc.hook_add(UC_HOOK_CODE, replace, begin=address, end=address)
    return stats

"""Read-only private oracle audit; does not replace any stock instructions."""
from unicorn import UC_HOOK_CODE, arm64_const as arm

from pen_edge_samples import select_samples


def install_edge_sample_audit(runtime):
    stats = {'calls': 0, 'axes': [0, 0], 'low': 0, 'high': 0}
    pending = None

    def start(uc, address, size, unused):
        nonlocal pending
        if pending is not None:
            raise ValueError('Nested sample selection is not supported')
        axis = uc.reg_read(arm.UC_ARM64_REG_X27)
        if axis not in (0, 1) or uc.reg_read(arm.UC_ARM64_REG_W23) != axis:
            raise ValueError('Unverified axis relationship')
        sp = uc.reg_read(arm.UC_ARM64_REG_SP)
        expected = select_samples(
            uc.reg_read(arm.UC_ARM64_REG_W22),
            uc.reg_read(arm.UC_ARM64_REG_W11),
            uc.reg_read(arm.UC_ARM64_REG_W12),
            runtime.read(sp+0x20+axis, '<B')[0],
            runtime.read(sp+0x18+axis, '<B')[0])
        tip = uc.reg_read(arm.UC_ARM64_REG_X26)
        ring = sp+0xd0+axis*72
        values = {}
        for regs, indices, base in (
                ((2, 3), expected.tip, tip+axis*72),
                ((0, 4, 5), expected.cross_tip, tip+(axis ^ 1)*72),
                ((7, 16, 17), expected.ring, ring)):
            for reg, index in zip(regs, indices):
                values[reg] = runtime.read(base+8*index, '<Q')[0]
        pending = (axis, expected, values, uc.reg_read(arm.UC_ARM64_REG_X24)+axis, ring)

    def finish(uc, address, size, unused):
        nonlocal pending
        if pending is None:
            raise ValueError('Missing sample selection entry')
        axis, expected, values, offset_address, ring = pending
        for reg, value in values.items():
            if uc.reg_read(getattr(arm, 'UC_ARM64_REG_D'+str(reg))) != value:
                raise ValueError(f'Edge sample mismatch: axis {axis}, D{reg}')
        if (runtime.read(offset_address, '<B')[0] != expected.offset
                or uc.reg_read(arm.UC_ARM64_REG_W1) != expected.low
                or uc.reg_read(arm.UC_ARM64_REG_W2) != expected.high
                or uc.reg_read(arm.UC_ARM64_REG_X12) != expected.far_ring
                or uc.reg_read(arm.UC_ARM64_REG_X15) != ring):
            raise ValueError('Edge sample metadata mismatch')
        stats['calls'] += 1
        stats['axes'][axis] += 1
        stats['low'] += expected.low
        stats['high'] += expected.high
        pending = None

    runtime.uc.hook_add(UC_HOOK_CODE, start, begin=0x672f28, end=0x672f28)
    runtime.uc.hook_add(UC_HOOK_CODE, finish, begin=0x673028, end=0x673028)
    return stats

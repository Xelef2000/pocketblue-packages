"""Private pinned-build bridge for independent signal-voltage normalization."""
from unicorn import UC_HOOK_CODE, arm64_const as arm

from pen_voltage_normalization import normalize


def install_reference_voltage_normalization(runtime):
    stats = {'calls': 0}

    def replace(uc, address, size, unused):
        obj, inp, aux, tip_out, ring_out = [uc.reg_read(reg) for reg in (
            arm.UC_ARM64_REG_X0, arm.UC_ARM64_REG_X1, arm.UC_ARM64_REG_X2,
            arm.UC_ARM64_REG_X3, arm.UC_ARM64_REG_X4)]
        config = runtime.read(obj + 0x10, '<Q')[0]
        voltage = runtime.read(inp + 0x3f4, '<f')[0]
        reference = runtime.read(config + 0x128, '<f')[0]
        tip = runtime.read(aux + 0x7d0, '<18I')
        ring = runtime.read(aux + 0x818, '<18I')
        normalized = normalize(voltage, reference, (tip[:9], tip[9:]), (ring[:9], ring[9:]))
        for out, axes in zip((tip_out, ring_out), normalized):
            runtime.write(out, '<18d', *(axes[0] + axes[1]))
        stats['calls'] += 1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    runtime.uc.hook_add(UC_HOOK_CODE, replace, begin=0x680828, end=0x680828)
    return stats

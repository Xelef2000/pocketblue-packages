"""Private oracle bridge for the independent earlier tip-offset correction."""
from unicorn import UC_HOOK_CODE, arm64_const as arm
from pen_tip_offset import TipOffset


def install_reference_tip_offset(runtime):
    stats = {'calls': 0, 'accepted': 0, 'rejected': 0}

    def replace(uc, address, size, unused):
        obj, inp, out = (uc.reg_read(reg) for reg in
                         (arm.UC_ARM64_REG_X0, arm.UC_ARM64_REG_X1, arm.UC_ARM64_REG_X2))
        coefficients = runtime.read(obj + 0x10, '<Q')[0]
        scales, config = runtime.read(obj + 0x108, '<QQ')
        history = runtime.read(obj + 0xb30, '<5dI')
        stage = TipOffset(list(history[:5]), history[5], runtime.read(obj + 0x93c, '<B')[0])
        result = stage.update(
            runtime.read(obj + 0x9e0, '<2d'), runtime.read(obj + 0x9f0, '<2d'),
            *runtime.read(out + 0x60, '<HH'), runtime.read(inp, '<I')[0],
            bool(runtime.read(out + 0x81, '<B')[0]),
            (*runtime.read(coefficients + 0x50, '<3f'), *runtime.read(coefficients + 0x60, '<2f')),
            *runtime.read(config + 0x4d4, '<3f'), runtime.read(scales + 0x60, '<2f'))
        runtime.write(obj + 0xb30, '<5dI', *stage.history, stage.previous_counter)
        runtime.write(obj + 0x93c, '<B', stage.entry_field)
        runtime.write(out + 0x64, '<ii', *result[:2])
        runtime.write(out + 0x81, '<B', result[2])
        stats['calls'] += 1
        stats['accepted' if result[2] else 'rejected'] += 1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    runtime.uc.hook_add(UC_HOOK_CODE, replace, begin=0x66b8f0, end=0x66b8f0)
    return stats

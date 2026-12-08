"""Private bridge for per-identity tip-normalizer state."""
from unicorn import UC_HOOK_CODE, arm64_const as arm
from pen_tip_normalizer import tip_normalizer


def install_reference_tip_normalizer(runtime):
    stats = {'calls': 0, 'reuse_history': 0, 'identities': {}, 'phases': {}}

    def replace(uc, address, size, unused):
        aux = uc.reg_read(arm.UC_ARM64_REG_X1)
        inp = uc.reg_read(arm.UC_ARM64_REG_X2)
        identity = runtime.read(inp+0x2b0, '<B')[0]
        if identity not in (0, 1, 2):
            raise ValueError('Unverified normalizer identity')
        phase = runtime.read(inp+0x2b8, '<B')[0]
        history_address = aux+0x940+identity*16
        flag_address = aux+0xdb0+identity
        methods = runtime.read(aux+0xe44, '<2I')
        value, history, flag, methods_out = tip_normalizer(
            runtime.read(aux+0x860, '<10d'), methods,
            runtime.read(history_address, '<2d'), runtime.read(flag_address, '<B')[0], phase)
        runtime.write(aux+0xde0, '<d', value)
        runtime.write(history_address, '<2d', *history)
        runtime.write(flag_address, '<B', flag)
        runtime.write(aux+0xe44, '<2I', *methods_out)
        stats['calls'] += 1
        stats['reuse_history'] += int(methods == (4, 4))
        for key, entry in (('identities', identity), ('phases', phase)):
            stats[key][str(entry)] = stats[key].get(str(entry), 0)+1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    runtime.uc.hook_add(UC_HOOK_CODE, replace, begin=0x671644, end=0x671644)
    return stats

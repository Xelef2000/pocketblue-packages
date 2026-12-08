from unicorn import UC_HOOK_CODE, arm64_const as arm
from pen_snr import run_snr


def install_reference_pen_snr(r):
    stats = dict(calls=0)

    def replace(uc, address, size, unused):
        source = bytes(uc.mem_read(uc.reg_read(arm.UC_ARM64_REG_X0), 0x18))
        raw = int.from_bytes(source[:8], "little")
        result = run_snr(bytes(uc.mem_read(raw, 0xD90)), source)
        uc.mem_write(uc.reg_read(arm.UC_ARM64_REG_X1), result)
        stats["calls"] += 1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    r.uc.hook_add(UC_HOOK_CODE, replace, begin=0x69C424, end=0x69C424)
    return stats

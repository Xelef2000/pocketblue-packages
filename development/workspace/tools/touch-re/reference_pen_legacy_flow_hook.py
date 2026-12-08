"""Private adapter replacing the complete legacy digital decision path."""

from unicorn import UC_HOOK_CODE, arm64_const as arm
from pen_legacy_flow import LegacyDigital


def run_legacy(r, obj, output, source):
    cfg = r.read(obj + 0x20, "<Q")[0]
    reference, signals = r.read(source, "<2Q")
    mode = r.read(source + 0x11, "<B")[0]
    selected = signals + (0 if mode == 1 else 0x300)
    state = LegacyDigital(bytes(r.uc.mem_read(obj, 0x34)))
    result = state.update(
        bytes(r.uc.mem_read(output, 16)),
        mode,
        tuple(r.read(selected + off, "<I")[0] for off in (4, 0x34, 0x64, 0x94)),
        r.read(reference + 4, "<2h")
        + (r.read(selected + 0x10, "<h")[0], r.read(selected + 0x22, "<h")[0]),
        r.read(cfg + 0xE0, "<I")[0],
        r.read(cfg + 0x24C, "<2B"),
    )
    r.uc.mem_write(obj, bytes(state.data))
    r.uc.mem_write(output, bytes(result))


def install_reference_pen_legacy_flow(r):
    stats = dict(calls=0, resets=0)

    def replace(uc, address, size, unused):
        obj = uc.reg_read(arm.UC_ARM64_REG_X0)
        if address == 0x6912EC:
            state = LegacyDigital(bytes(uc.mem_read(obj, 0x34)))
            state.reset()
            uc.mem_write(obj, bytes(state.data))
            stats["resets"] += 1
        else:
            run_legacy(
                r,
                obj,
                uc.reg_read(arm.UC_ARM64_REG_X1),
                uc.reg_read(arm.UC_ARM64_REG_X2),
            )
        stats["calls"] += 1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    for address in (0x691460, 0x6912EC):
        r.uc.hook_add(UC_HOOK_CODE, replace, begin=address, end=address)
    return stats

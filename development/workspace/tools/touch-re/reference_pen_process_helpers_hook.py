from unicorn import UC_HOOK_CODE, arm64_const as arm
from pen_process_helpers import hover_height, prepare_magnitudes


def run_hover(r, obj, output, source):
    cfg = r.read(r.symbol("_ZN13PenProcessing5mpIirE"), "<Q")[0]
    value = hover_height(
        r.read(obj + 0x18, "<I")[0],
        r.read(obj + 0x20, "<I")[0],
        r.read(source + 0x18, "<B")[0],
        r.read(cfg + 0x2C, "<I")[0],
        r.read(cfg + 0x34, "<I")[0],
    )
    r.write(output + 0xBC, "<B", value)
    r.write(r.symbol("_ZN12PenHistoryDb9mInstanceE"), "<B", value)


def run_prepare(r, source, output, target):
    data = bytearray(r.uc.mem_read(target, 0x68))
    prepare_magnitudes(
        bytes(r.uc.mem_read(source, 0x12E9)),
        bytes(r.uc.mem_read(output, 0x1C)),
        data,
        source,
        bytes(r.uc.mem_read(0x2A39EC, 8)),
    )
    r.uc.mem_write(target, bytes(data))


def install_reference_pen_process_helpers(r):
    stats = dict(calls=0, hover=0, prepare=0)

    def replace(uc, address, size, unused):
        args = [
            uc.reg_read(reg)
            for reg in (
                arm.UC_ARM64_REG_X0,
                arm.UC_ARM64_REG_X1,
                arm.UC_ARM64_REG_X2,
                arm.UC_ARM64_REG_X3,
            )
        ]
        if address == 0x683450:
            run_hover(r, *args[:3])
            stats["hover"] += 1
        else:
            run_prepare(r, *args[1:])
            stats["prepare"] += 1
        stats["calls"] += 1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    for address in (0x683450, 0x68D744):
        r.uc.hook_add(UC_HOOK_CODE, replace, begin=address, end=address)
    return stats

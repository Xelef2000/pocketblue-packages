from unicorn import UC_HOOK_CODE, arm64_const as arm
from pen_highfreq_hover import highfreq_hover


def run_highfreq_hover(r, obj, source, x, y):
    data = bytearray(r.uc.mem_read(obj, 0xD68))
    incoming = bytes(r.uc.mem_read(source, 0x408))
    profile = bytes(r.uc.mem_read(r.read(obj + 0x10, "<Q")[0], 8))
    config = bytes(r.uc.mem_read(r.read(obj + 0x110, "<Q")[0], 0x4C0))
    db = r.read(0xC2E238, "<Q")[0]
    size = max(0x28, 0x14C + incoming[0x2B7] * 8)
    database = bytearray(r.uc.mem_read(db, size))
    highfreq_hover(data, incoming, profile, config, database, (x, y))
    r.uc.mem_write(obj, bytes(data))
    r.uc.mem_write(db + 0x24, bytes(database[0x24:0x28]))


def install_reference_pen_highfreq_hover(r):
    stats = dict(calls=0)

    def replace(uc, address, size, unused):
        run_highfreq_hover(
            r,
            *(
                uc.reg_read(reg)
                for reg in (
                    arm.UC_ARM64_REG_X0,
                    arm.UC_ARM64_REG_X1,
                    arm.UC_ARM64_REG_X2,
                    arm.UC_ARM64_REG_X3,
                )
            ),
        )
        stats["calls"] += 1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    r.uc.hook_add(UC_HOOK_CODE, replace, begin=0x66DCFC, end=0x66DCFC)
    return stats

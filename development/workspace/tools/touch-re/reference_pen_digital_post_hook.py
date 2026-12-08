from unicorn import UC_HOOK_CODE, arm64_const as arm
from pen_digital_post import DigitalPost


def run_digital_post(r, obj, source):
    cfg = r.read(obj, "<Q")[0]
    digital_cfg = r.read(obj + 0x1648, "<Q")[0]
    model = DigitalPost(
        bytes(r.uc.mem_read(obj, 0x1708)),
        r.read(cfg + 0x24C, "<2B"),
        r.read(digital_cfg, "<2H"),
    )
    model.update(bytes(r.uc.mem_read(source, 0x150)))
    r.uc.mem_write(obj, bytes(model.data))


def install_reference_pen_digital_post(r):
    stats = dict(calls=0)

    def replace(uc, address, size, unused):
        run_digital_post(
            r, uc.reg_read(arm.UC_ARM64_REG_X0), uc.reg_read(arm.UC_ARM64_REG_X1)
        )
        stats["calls"] += 1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    r.uc.hook_add(UC_HOOK_CODE, replace, begin=0x5F1230, end=0x5F1230)
    return stats

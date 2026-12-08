from unicorn import UC_HOOK_CODE, arm64_const as arm
from pen_analog_zero_features import moments, features, quadratic


def run_zero_features(r, address, source, out, extra=0):
    if address == 0x694DAC:
        values = moments(r.read(source, "<36f"), [0.0] * 20)
        r.write(out, "<10f", *values[:10])
        r.write(out + 40, "<3f", *values[10:13])
        r.write(out + 60, "<3f", *values[15:18])
    elif address == 0x6950B0:
        r.write(extra, "<14f", *features(r.read(source, "<20f"), r.read(out, "<2i")))
    elif address == 0x6944A4:
        r.write(out, "<182f", *quadratic(r.read(source, "<14f")))
    else:
        raise ValueError("unknown zero-force feature entry")


def install_reference_pen_analog_zero_features(r):
    stats = dict(calls=0)

    def replace(uc, address, size, unused):
        run_zero_features(
            r,
            address,
            *(uc.reg_read(getattr(arm, "UC_ARM64_REG_X" + str(i))) for i in range(3)),
        )
        stats["calls"] += 1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    for address in (0x694DAC, 0x6950B0, 0x6944A4):
        r.uc.hook_add(UC_HOOK_CODE, replace, begin=address, end=address)
    return stats

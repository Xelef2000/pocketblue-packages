"""Manager window preparation, panel routing and small native state transfers."""

import math
from unicorn import UC_HOOK_CODE, arm64_const as arm
from pen_pressure import f32
from pen_pressure_curve import signed_conversion
from reference_pen_process_reset_hook import run_process_reset


def run_manager_prepare(r, address, args):
    get = lambda p, fmt: r.read(p, fmt)[0]
    obj, source = args[:2]
    if address == 0x64B488:
        for i in range(49):
            if get(0x2A379C + 8 * i, "<B") == obj & 255:
                return get(0x2A379D + 8 * i, "<B")
        return 62
    if address == 0x2EF6A8:
        r.write(obj + 0x25B, "<B", source & 1)
        return
    if address == 0x3617EC:
        run_process_reset(r, obj + 0x1C40, obj + 0x1E0)
        return
    database = get(0xC2DF90, "<Q")
    if not get(get(0xC2DF88, "<Q"), "<B") & 1:
        raise ValueError(
            "manager preparation requires initialized private configuration"
        )
    cfg = get(database, "<Q")
    if address == 0x361554:
        mode = get(source + 0x30, "<I")
        if mode >= 17:
            raise ValueError("window type outside captured pen layout")
        r.write(obj + 0x294, "<I", mode)
        r.uc.mem_write(obj + 0x1F8, bytes(r.uc.mem_read(source + 0x14, 4)))
        r.uc.mem_write(obj + 0x1E3, bytes(r.uc.mem_read(source + 3, 4)))
        r.uc.mem_write(obj + 0x1E0, bytes(r.uc.mem_read(source, 4)))
        duration = get(source + 0x134C, "<f")
        if duration == 0.0:
            duration = 8.0
        r.write(obj + 0x250, "<f", duration)
        r.write(source + 0x19, "<B", get(obj + 0x47E, "<B"))
        r.write(source + 0x20, "<B", int(get(obj + 0x354, "<I") == 1))
        unsigned = get(cfg + 0xCD0, "<B")
        r.write(source + 0x37, "<B", unsigned)
        r.write(obj + 0x4EA, "<H", 0)
        relative = get(get(0xC2E410, "<Q") + mode * 2, "<H")
        timestamp = f32(f32(duration * relative) + f32(get(source + 0x1348, "<I")))
        if unsigned == 1:
            value = (
                0
                if math.isnan(timestamp) or timestamp <= 0
                else 0xFFFFFFFF
                if timestamp >= 0xFFFFFFFF
                else int(timestamp)
            )
        else:
            value = signed_conversion(timestamp) & 0xFFFFFFFF
        r.write(obj + 0x284, "<I", value)
        feedback, guard = get(0xC2E080, "<Q"), get(0xC2E078, "<Q")
        if not get(guard, "<B") & 1:
            for off in range(0x270, 0x319, 24):
                r.write(feedback + off, "<3Q", feedback + off + 8, 0, 0)
            r.write(feedback + 0x330, "<Q", 0)
            r.write(feedback + 0x340, "<Q", 0)
            r.write(guard, "<B", 1)
        r.write(feedback + 0x25B, "<B", int(get(obj + 0x34A8, "<I") != 0))
        vendor = get(get(obj + 0x34F8, "<Q") + 0x144, "<B")
        r.write(
            source + 0x34, "<2B", vendor, run_manager_prepare(r, 0x64B488, [vendor, 0])
        )
    elif address == 0x3652D4:
        r.write(source + 0x15, "<B", 0)
        if get(cfg + 0x38, "<B") <= 2:
            return
        posture, guard = get(0xC2DFD0, "<Q"), get(0xC2DFC8, "<Q")
        if not get(guard, "<B") & 1:
            r.write(posture + 0x38, "<2Q", 0, 0)
            r.write(guard, "<B", 1)
        gap = get(posture + 0x30, "<I")
        boundary = (get(cfg + 0x68, "<I") + (gap >> 1)) & 0xFFFFFFFF
        if boundary >= 0x80000000:
            boundary -= 0x100000000
        x = get(source + 4, "<i")
        left = get(posture + 4, "<I")
        if x > boundary:
            if get(cfg + 0x863, "<B"):
                if get(posture + 0x20, "<B") & 1:
                    x += gap
                r.write(source + 4, "<I", (x - boundary) & 0xFFFFFFFF)
            region = int(left == 0)
        else:
            region = left & 255
        r.write(source + 0x15, "<B", region)
        r.write(obj + 0x144, "<I", region)
    else:
        raise ValueError("unsupported manager preparation entry")


def install_reference_pen_manager_prepare(r):
    stats = dict(calls=0)

    def replace(uc, address, size, unused):
        args = [uc.reg_read(getattr(arm, "UC_ARM64_REG_X" + str(i))) for i in range(2)]
        value = run_manager_prepare(r, address, args)
        if value is not None:
            uc.reg_write(arm.UC_ARM64_REG_X0, value)
        stats["calls"] += 1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    for address in (0x64B488, 0x2EF6A8, 0x3617EC, 0x361554, 0x3652D4):
        r.uc.hook_add(UC_HOOK_CODE, replace, begin=address, end=address)
    return stats

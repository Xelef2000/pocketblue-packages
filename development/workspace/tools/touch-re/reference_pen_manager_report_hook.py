"""Final HID pen report packing with private orientation configuration.

Transcendentals use the same host math convention as the replay oracle.
This does not establish independent Android libm equivalence.
"""

import math
from unicorn import UC_HOOK_CODE, arm64_const as arm
from pen_pressure import f32
from pen_pressure_curve import signed_conversion


def prepare_report(r, obj, source, out, timestamp, transform):
    get = lambda p, fmt: r.read(p, fmt)[0]
    r.write(out, "<2B", 1, get(source + 2, "<B"))
    r.uc.mem_write(out + 4, bytes(r.uc.mem_read(source + 4, 8)))
    scale = f32(15.999755859375)
    pressure = min(f32(get(source + 12, "<H") * scale), 65535.0)
    r.write(out + 12, "<H", signed_conversion(pressure) & 65535)
    timestamp &= 65535
    previous = get(0xD2A140, "<I")
    delta = (previous - timestamp) & 0xFFFFFFFF
    if delta >= 0x80000000:
        delta -= 0x100000000
    if delta < 150 and timestamp <= (
        previous if previous < 0x80000000 else previous - 0x100000000
    ):
        timestamp = previous + 1
    r.write(0xD2A140, "<I", timestamp & 65535 if get(out + 1, "<B") else 0)
    r.write(out + 18, "<H", timestamp & 65535)
    r.write(out + 20, "<B", get(source + 3, "<B"))
    tilt, azimuth = r.read(source + 14, "<2H")
    if tilt == 65535 or azimuth == 65535:
        r.write(out + 14, "<I", 0)
        return
    if tilt >> 3 > 1124:
        tilt = 8999
        r.write(source + 14, "<H", tilt)
    pi = get(0xA0EB0, "<d")
    tangent = math.tan(float(f32(tilt / 100.0)) * pi / 180.0)
    angle = float(f32(f32(36000.0 - azimuth) / 100.0)) * pi / 180.0
    sine, cosine = math.sin(angle), math.cos(angle)
    database = get(0xC2DF90, "<Q")
    if get(get(database, "<Q") + 0x48, "<B") != 1:
        sine, cosine = cosine, sine
    for offset, component in ((14, sine), (16, cosine)):
        value = math.atan(component * tangent) * 180.0 / pi * 100.0 + 0.0
        r.write(out + offset, "<H", signed_conversion(value) & 65535)
    if transform & 255 == 1:
        x, y = r.read(out + 4, "<2I")
        if get(get(obj + 0x1C0, "<Q"), "<B"):
            x = (get(obj + 0x150, "<I") - x) & 0xFFFFFFFF
        if get(get(obj + 0x1C8, "<Q"), "<B"):
            y = (get(obj + 0x154, "<I") - y) & 0xFFFFFFFF
        if get(get(obj + 0x1D0, "<Q"), "<B"):
            x, y = y, x
        r.write(out + 4, "<2I", x, y)


def install_reference_pen_manager_report(r):
    stats = dict(calls=0)

    def replace(uc, address, size, unused):
        prepare_report(
            r, *(uc.reg_read(getattr(arm, "UC_ARM64_REG_X" + str(i))) for i in range(5))
        )
        stats["calls"] += 1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    r.uc.hook_add(UC_HOOK_CODE, replace, begin=0x363878, end=0x363878)
    return stats

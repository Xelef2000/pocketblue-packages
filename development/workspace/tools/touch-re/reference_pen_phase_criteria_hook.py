"""Bounded phase consistency test using reconstructed stock angle approximation."""

from unicorn import UC_HOOK_CODE, arm64_const as arm
from pen_acos import f32
from pen_trig import bearing
import struct


def run_phase_criteria(
    r, obj, source, bins, axis, transmitter, peak, threshold, angle, flags
):
    get = lambda p, fmt: r.read(p, fmt)[0]
    if (
        axis not in (0, 1)
        or transmitter not in (0, 1)
        or any(not 0 <= index < 9 for index in bins)
    ):
        raise ValueError("phase input outside two axes and nine bins")
    selector = get(source + 0x2B1 + transmitter * 2 + axis, "<B")
    if selector >= 16:
        raise ValueError("phase DFT selector outside bounded bank")
    raw = get(source + 0x290, "<Q") + selector * 0x30 + (0x300 if axis == 0 else 0)
    peak = ((peak + 128) & 255) - 128
    center = get(raw + 0x2E, "<b")
    delta = ((peak - center + 128) & 255) - 128
    index = ((delta + 4 + 128) & 255) - 128
    if not 0 <= index < 9:
        raise ValueError("phase reference bin outside nine-bin window")

    def components(index):
        return get(raw + 8 + index * 2, "<h"), get(raw + 0x1A + index * 2, "<h")

    reference = bearing(*components(index))
    if ((delta + 2) & 255) > 4 or peak == -1 or center == -1:
        r.write(obj + 0xD0, "<H", (get(obj + 0xD0, "<H") + 1) & 65535)
        return 0
    for index, enabled in zip(bins, flags):
        if not enabled & 1:
            continue
        real, imag = components(index)
        if ((real * real + imag * imag) & 0xFFFFFFFF) < threshold:
            continue
        difference = abs(f32(bearing(real, imag) - reference))
        wrap = f32(360.0 - difference)
        if wrap <= difference:
            difference = wrap
        failure = angle < difference
        if failure:
            r.write(obj + 0xD2, "<H", (get(obj + 0xD2, "<H") + 1) & 65535)
            return 1
    return 2


def install_reference_pen_phase_criteria(r):
    stats = dict(calls=0)

    def replace(uc, address, size, unused):
        args = [uc.reg_read(getattr(arm, "UC_ARM64_REG_X" + str(i))) for i in range(8)]
        sp = uc.reg_read(arm.UC_ARM64_REG_SP)
        peak = r.read(sp, "<b")[0]
        threshold = r.read(sp + 8, "<I")[0]
        flags = [r.read(sp + 16 + i * 8, "<B")[0] for i in range(4)]
        angle = struct.unpack(
            "<f", struct.pack("<I", uc.reg_read(arm.UC_ARM64_REG_S0))
        )[0]
        result = run_phase_criteria(
            r,
            args[0],
            args[1],
            [x & 255 for x in args[2:6]],
            args[6] & 0xFFFFFFFF,
            args[7] & 0xFFFFFFFF,
            peak,
            threshold,
            angle,
            flags,
        )
        uc.reg_write(arm.UC_ARM64_REG_X0, result)
        stats["calls"] += 1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    r.uc.hook_add(UC_HOOK_CODE, replace, begin=0x67D660, end=0x67D660)
    return stats

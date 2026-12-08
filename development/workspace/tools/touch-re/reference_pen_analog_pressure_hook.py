"""Analog pressure and position orchestration over reconstructed stages."""

from unicorn import UC_HOOK_CODE, arm64_const as arm
from reference_pen_position_flow_hook import make_position_flow
from reference_pen_beacon_transfer_hook import vendor_entry, last_voltage
from reference_pen_pressure_index_hook import run_pressure_index


def make_analog_pressure(r):
    position = make_position_flow(r)
    scratch = r.alloc(0x560)
    posin, posout, valid, results = (
        scratch,
        scratch + 0x410,
        scratch + 0x530,
        scratch + 0x538,
    )
    get = lambda p, fmt: r.read(p, fmt)[0]

    def level(obj, out, source, valid, results, posout):
        r.uc.mem_write(posin, bytes(0x400))

        def copy(target, start, size):
            r.uc.mem_write(posin + target, bytes(r.uc.mem_read(source + start, size)))

        copy(0, 0x30C, 4)
        copy(4, 0, 0x28C)
        copy(0x290, 0x290, 16)
        r.write(posin + 0x2B0, "<B", 5)
        for target, start in (
            (0x2B6, 0x31B),
            (0x2B7, 0x310),
            (0x2B8, 0x2E4),
            (0x2B9, 0x333),
            (0x2BA, 0x330),
            (0x2BB, 0x331),
            (0x2BC, 0x31C),
            (0x2C8, 0x2ED),
            (0x2C9, 0x2EC),
            (0x3F0, 0x332),
        ):
            copy(target, start, 1)
        r.write(posin + 0x400, "<Q", vendor_entry(r, get(source + 0x2EC, "<B")))
        copy(0x3EC, 0x454, 4)
        copy(0x2CC, 0x334, 0x120)
        if not last_voltage(r, get(0xC2E238, "<Q") + 0x2C, posin + 0x3F4):
            r.write(posin + 0x3F4, "<f", 1.0)
        first, second = r.read(valid, "<2B")
        if not get(source + 0x316, "<B"):
            if not first:
                r.write(out, "<H", get(results + 4, "<H"))
                return
            if not second:
                r.write(out, "<H", get(results, "<H"))
                return
            px, py = get(results + 2, "<B"), get(results + 6, "<B")
            if abs(px - py) > 1:
                return
            value = get(results, "<H")
            r.write(out, "<H", value)
            if not value or px != py:
                return
            r.write(posin + 0x2B1, "<2B", px, px)
        else:
            if not first or not second:
                return
            r.write(posin + 0x2B1, "<H", 0x606)
        position(get(obj, "<Q"), posout, posin)
        r.write(obj + 0x38, "<B", 1)

    def run(obj, out, source):
        r.uc.mem_write(posout, bytes(0x11C))
        r.write(valid, "<H", 0)
        r.write(results, "<Q", 0)
        r.write(posout + 0x50, "<Q", get(source + 0x2F0, "<Q"))
        for target, start in ((0x80, 0x312), (0x82, 0x31A), (0x83, 0x319)):
            r.write(posout + target, "<B", get(source + start, "<B"))
        r.write(out, "<H", 0)
        r.write(obj + 0x38, "<B", 0)
        active = get(source + 0x314, "<B")
        if not active and not get(source + 0x316, "<B"):
            return
        if active:
            masks = r.read(source + 0x34, "<2I")
            r.write(obj + 0x39, "<B", int(bool(masks[0] & 1) and bool(masks[1] & 1)))
            for axis, mask in enumerate(masks):
                if not mask & 0x7F:
                    continue
                raw = get(source + 0x290, "<Q") + (0x300 if axis == 0 else 0)
                r.write(out + 2, "<B", 0)
                r.write(out, "<H", 0)
                r.write(obj + 8, "<I", 0)
                r.write(obj + 0xC + axis * 4, "<I", 0)
                first, last = r.read(get(obj + 0x40, "<Q") + 4, "<2B")
                if last >= 16:
                    raise ValueError("analog pressure antenna outside DFT window")
                maximum = 0
                for antenna in range(first, last + 1):
                    power = get(raw + antenna * 0x30 + 4, "<I")
                    if mask >> antenna & 1 and maximum < power:
                        maximum = power
                        r.write(obj + 0x18, "<B", antenna)
                        r.write(obj + 8, "<I", power)
                        r.write(obj + 0xC + axis * 4, "<I", power)
                run_pressure_index(r, 0x685570, obj, source, raw, axis)
                run_pressure_index(r, 0x685660, obj, results + axis * 4, raw, axis)
                r.write(valid + axis, "<B", 1)
        level(obj, out, source, valid, results, posout)
        if active:
            r.uc.mem_write(out + 0x31, bytes(r.uc.mem_read(obj + 0x38, 2)))
        if get(obj + 0x38, "<B"):
            for target, start, size in (
                (0x30, 0x80, 1),
                (0x1C, 0x58, 8),
                (0x14, 0x50, 8),
                (0x33, 0x83, 1),
                (0x34, 0x82, 1),
                (8, 0x74, 8),
                (0x10, 0x7C, 4),
                (0x24, 0x64, 8),
                (0x36, 0x87, 1),
            ):
                r.uc.mem_write(out + target, bytes(r.uc.mem_read(posout + start, size)))
            if get(posout + 0x87, "<B"):
                r.uc.mem_write(out + 0x38, bytes(r.uc.mem_read(posout + 0x88, 0x90)))
        else:
            for target, start, size in (
                (0x14, 0x2F0, 8),
                (0x30, 0x312, 1),
                (0x1C, 0x2F8, 8),
                (0x33, 0x319, 1),
                (0x34, 0x31A, 1),
                (8, 0x2D8, 12),
                (0x24, 0x300, 8),
            ):
                r.uc.mem_write(out + target, bytes(r.uc.mem_read(source + start, size)))
        r.write(out + 0x35, "<B", get(source + 0x311, "<B"))

    return run


def install_reference_pen_analog_pressure(r):
    run = make_analog_pressure(r)
    stats = dict(calls=0)

    def replace(uc, address, size, unused):
        run(*(uc.reg_read(getattr(arm, "UC_ARM64_REG_X" + str(i))) for i in range(3)))
        stats["calls"] += 1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    r.uc.hook_add(UC_HOOK_CODE, replace, begin=0x684E20, end=0x684E20)
    return stats

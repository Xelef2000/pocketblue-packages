"""Whole magnitude-to-bits processing over reconstructed antenna algorithms."""

from unicorn import UC_HOOK_CODE, arm64_const as arm
from reference_pen_mag_helpers_hook import run_mag_helper
from reference_pen_mag_free_hook import search_free, process_free
from reference_pen_mag_blocked_hook import search_blocked, process_blocked
from reference_pen_process_helpers_hook import run_prepare


def make_mag_flow(r):
    scratch = r.alloc(0x50)
    free, blocked, lookup_pointer, state, temp = (
        scratch,
        scratch + 0x10,
        scratch + 0x30,
        scratch + 0x38,
        scratch + 0x40,
    )
    get = lambda p, fmt: r.read(p, fmt)[0]

    def run(obj, out, source):
        r.uc.mem_write(scratch, bytes(0x50))
        r.uc.mem_write(out, bytes(0x34))
        mode = get(source + 0x41, "<B")
        count = get(source + 0x40, "<B")
        if mode == 0:
            r.write(obj + 0x5AC, "<B", 0)
        if (
            get(source + 0x5C, "<I") == 1
            and (mode != 0 or get(source + 0x44, "<I") == 2)
        ) or get(source + 0x61, "<B"):
            return
        r.write(out + 0x30, "<B", 1)
        windows = get(source + 0x58, "<B")
        if windows > 16 or count > 8 or mode > 5:
            raise ValueError("magnitude input outside bounded capture layout")
        raw = get(source, "<Q")
        for window in range(windows):
            for axis in range(2):
                pointer = raw + window * 0x30 + (0x300 if axis == 0 else 0)
                values = r.read(pointer + 8, "<18h")
                r.write(
                    obj + 0x124 + window * 0x48 + axis * 0x24,
                    "<9I",
                    *[
                        (values[i] * values[i] + values[i + 9] * values[i + 9])
                        & 0xFFFFFFFF
                        for i in range(9)
                    ],
                )
        run_mag_helper(r, 0x68D7C8, [obj, source, lookup_pointer])
        lookup = get(lookup_pointer, "<Q")
        found = False
        if count and not lookup:
            raise ValueError("magnitude lookup missing for captured process mode")
        for bit in range(count):
            primary = (
                bit < 2
                if mode in (0, 1, 2)
                else (bit & 0xFB) == 0
                if mode == 4
                else bit == 0
                if mode == 5
                else False
            )
            ring = int(bit == 0) if mode in (1, 2) else int(bit < 4) if mode == 4 else 0
            noise = run_mag_helper(r, 0x68EA14, [obj, source])
            if primary:
                initial = get(obj + 0x5A8, "<I")
                r.write(obj + 0xE0, "<B", 9)
                r.write(obj + 0x5AD, "<B", 0)
                r.write(obj + 0x5A4, "<I", initial)
                jnr = get(source + 0x50, "<Q")
                check_x = mode != 5 or get(jnr + 0x34, "<I") & 0x81 == 0x81
                check_y = mode != 5 or get(jnr + 0x38, "<I") & 0x81 == 0x81
                a, b = r.read(0x2A39F5 + mode * 2, "<2B")
                if max(a, b) >= 16:
                    raise ValueError(
                        "magnitude peak policy outside recorded DFT window"
                    )
                mismatch = False
                for axis, check in enumerate((check_x, check_y)):
                    if check:
                        difference = (
                            get(
                                raw + a * 0x30 + (0x300 if axis == 0 else 0) + 0x2E,
                                "<B",
                            )
                            - get(
                                raw + b * 0x30 + (0x300 if axis == 0 else 0) + 0x2E,
                                "<B",
                            )
                        ) & 255
                        signed = difference if difference < 128 else difference - 256
                        mismatch |= abs(signed) > get(source + 0x60, "<B")
                if mismatch:
                    r.write(out + bit * 4, "<I", 0)
                    r.write(out + 0x30, "<B", 0)
                    continue
                if not get(out + 0x30, "<B"):
                    continue
                use_blocked = initial == 3
                if get(source + 0x5C, "<I") != 1 and use_blocked:
                    run_mag_helper(r, 0x68EA4C, [obj, source, bit, lookup, ring])
                    if get(obj + 0x5A4, "<I") == 3:
                        run_mag_helper(r, 0x68EBA8, [obj, source, bit, lookup, ring])
                    use_blocked = get(obj + 0x5A4, "<I") == 3
                if not use_blocked:
                    axis = run_mag_helper(r, 0x68ED30, [obj])
                    if search_free(
                        r, obj, source, free, bit, state, lookup, axis, ring
                    ):
                        found = True
                        r.write(
                            out + bit * 4,
                            "<I",
                            process_free(
                                r,
                                obj,
                                source,
                                free,
                                bit,
                                lookup,
                                get(free + 4, "<I"),
                                int(get(state, "<I") != 0),
                                ring,
                                1,
                            ),
                        )
                        continue
                    use_blocked = get(state, "<I") == 2
                if use_blocked and search_blocked(
                    r, temp, obj, source, blocked, bit, state, lookup, noise, ring
                ):
                    found = True
                    r.write(
                        out + bit * 4,
                        "<I",
                        process_blocked(r, obj, source, blocked, bit, lookup, ring),
                    )
                    continue
                found = False
                r.write(out + bit * 4, "<I", 0)
                r.write(out + 0x30, "<B", 0)
            else:
                if not found:
                    r.write(out + bit * 4, "<I", 0)
                    r.write(out + 0x30, "<B", 0)
                    continue
                status = get(state, "<I")
                if status == 2:
                    value = process_blocked(r, obj, source, blocked, bit, lookup, ring)
                elif status in (0, 1):
                    value = process_free(
                        r,
                        obj,
                        source,
                        free,
                        bit,
                        lookup,
                        get(free + 4, "<I"),
                        status,
                        ring,
                        0,
                    )
                else:
                    value = 0
                r.write(out + bit * 4, "<I", value)
        for bit in range(count):
            r.write(out + 0x20 + bit, "<B", int(get(out + bit * 4, "<i") > 0))
        r.write(out + 0x28, "<B", count)
        r.write(out + 0x2C, "<I", get(obj + 0x5A4, "<I"))

    return run


def make_mag_process(r):
    run = make_mag_flow(r)

    def process(obj, out, digital, source, incoming):
        r.write(incoming + 0x60, "<B", r.read(obj + 0xC4, "<B")[0])
        run_prepare(r, source, out, incoming)
        run(obj + 0xE50, digital, incoming)
        if r.read(out + 0xB0, "<B")[0] == 4:
            r.write(digital + 0x29, "<B", r.read(source + 0x1E, "<B")[0])
        r.uc.mem_write(out + 0xF8, bytes(r.uc.mem_read(digital, 0x34)))

    return process


def install_reference_pen_mag_flow(r):
    run = make_mag_flow(r)
    stats = dict(calls=0)

    def replace(uc, address, size, unused):
        run(*(uc.reg_read(getattr(arm, "UC_ARM64_REG_X" + str(i))) for i in range(3)))
        stats["calls"] += 1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    r.uc.hook_add(UC_HOOK_CODE, replace, begin=0x68DE68, end=0x68DE68)
    return stats

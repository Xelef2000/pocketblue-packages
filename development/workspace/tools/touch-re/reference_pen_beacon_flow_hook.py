"""Whole beacon orchestration over owned position and blackprint algorithms."""

from unicorn import UC_HOOK_CODE, arm64_const as arm
from reference_pen_position_flow_hook import make_position_flow
from reference_pen_blackprint_hook import run_blackprint
from reference_pen_beacon_transfer_hook import run_beacon_transfer


def run_beacon_noise(r, obj, out, source):
    get = lambda p, fmt: r.read(p, fmt)[0]
    mode = get(source + 0x30A, "<B")
    cfg = get(get(0xC2E960, "<Q"), "<Q") + mode * 0x58
    count = get(cfg + 0x48, "<I")
    r.write(out + 0x8C, "<B", 0)
    if (
        mode not in (1, 2)
        or get(source + 0x30D, "<B")
        or get(source + 0x309, "<B") != 2
        or not count
    ):
        return
    if count > 255:
        raise ValueError("beacon noise count exceeds terminating byte loop")
    track = get(get(0xC2E958, "<Q"), "<Q") + get(source + 0x308, "<B") * 8
    thresholds = r.read(track + 0xC4, "<2I")
    raw = get(source + 0x290, "<Q")
    for i in range(count):
        antenna = get(cfg + 0x4D + i * 2, "<B")
        if antenna >= 16:
            raise ValueError("beacon noise antenna outside recorded DFT window")
        if thresholds[0] < get(raw + antenna * 0x30 + 0x304, "<I") or thresholds[
            1
        ] < get(raw + antenna * 0x30 + 4, "<I"):
            r.write(out + 0x8C, "<B", 1)
            break


def make_beacon_flow(r):
    position = make_position_flow(r)
    scratch = r.alloc(0x850)
    blackin, blackout, posin, posout = (
        scratch,
        scratch + 0x2D0,
        scratch + 0x2E0,
        scratch + 0x6F0,
    )

    def run(obj, out, source):
        r.write(out + 0x64, "<B", r.read(source + 0x30B, "<B")[0])
        r.uc.mem_write(blackin, bytes(0x2D0))
        r.write(blackout, "<H", 0)
        run_beacon_transfer(r, 0x663544, obj, blackin, source)
        run_blackprint(r, obj, blackout, blackin)
        run_beacon_transfer(r, 0x6635C8, obj, out, blackout)
        r.uc.mem_write(posin, bytes(0x408))
        r.uc.mem_write(posout, bytes(0x11C))
        run_beacon_transfer(r, 0x6635DC, obj, posin, source)
        position(r.read(obj + 0x28, "<Q")[0], posout, posin)

        def copy(target, start, size):
            r.uc.mem_write(out + target, bytes(r.uc.mem_read(posout + start, size)))

        for target, start, size in (
            (0x86, 0x80, 1),
            (0x62, 0x62, 2),
            (0x60, 0x60, 2),
            (0x68, 0x64, 8),
            (0x58, 0x58, 8),
            (0x50, 0x50, 8),
            (0x87, 0x81, 1),
            (0x78, 0x74, 8),
            (0x80, 0x7C, 4),
            (0x89, 0x82, 1),
            (0x88, 0x83, 1),
            (0x8A, 0x84, 1),
            (0x8B, 0x85, 1),
            (0x8D, 0x86, 1),
            (0x8E, 0x87, 1),
            (0x120, 0x118, 1),
        ):
            copy(target, start, size)
        if r.read(posout + 0x87, "<B")[0]:
            copy(0x90, 0x88, 0x90)
        if r.read(source + 0x30A, "<B")[0] in (1, 2):
            copy(0, 0, 0x50)
            copy(0x70, 0x6C, 8)
            r.write(obj + 0x20, "<Q", r.read(posout + 0x6C, "<Q")[0])
        else:
            r.write(out + 0x70, "<Q", r.read(obj + 0x20, "<Q")[0])
        run_beacon_noise(r, obj, out, source)

    return run


def install_reference_pen_beacon_flow(r):
    run = make_beacon_flow(r)
    stats = dict(calls=0, model_data="private vendor-derived compiled predictor data")

    def replace(uc, address, size, unused):
        run(*(uc.reg_read(getattr(arm, "UC_ARM64_REG_X" + str(i))) for i in range(3)))
        stats["calls"] += 1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    r.uc.hook_add(UC_HOOK_CODE, replace, begin=0x662EE0, end=0x662EE0)
    return stats

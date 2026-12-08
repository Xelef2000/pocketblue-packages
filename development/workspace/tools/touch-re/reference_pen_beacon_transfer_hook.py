"""Beacon input preparation and initialized vendor/voltage lookup leaves."""

from unicorn import UC_HOOK_CODE, arm64_const as arm


def vendor_entry(r, vendor):
    vendor &= 255
    cached = r.read(0xD2ECD0, "<Q")[0]
    if cached and r.read(cached + 4, "<B")[0] == vendor:
        return cached
    if vendor > 40:
        return 0
    pointer = r.read(0xC2D900 + vendor * 8, "<Q")[0]
    r.write(0xD2ECD0, "<Q", pointer)
    return pointer


def last_voltage(r, obj, out):
    if not r.read(obj + 0x1A, "<B")[0]:
        return 0
    index = r.read(obj + 0x1B, "<B")[0]
    item = obj + index * 29
    if not r.read(item + 0x25, "<B")[0]:
        return 0
    r.write(out, "<I", r.read(item + 0x26, "<I")[0])
    return 1


def run_beacon_transfer(r, address, obj, out, source):
    def copy(target, start, size):
        r.uc.mem_write(out + target, bytes(r.uc.mem_read(source + start, size)))

    if address == 0x663544:
        for target, start in (
            (0, 0x2A0),
            (8, 0x2A8),
            (16, 0x2B0),
            (24, 0x2B8),
            (32, 0x298),
            (40, 0x2D8),
            (0x2C0, 0x290),
        ):
            copy(target, start, 8)
        for target, start in ((0x30, 0x308), (0x31, 0x309), (0x32, 0x30C)):
            copy(target, start, 1)
        copy(0x34, 4, 0x28C)
        r.write(out + 0x2C8, "<B", 0)
    elif address == 0x6635C8:
        copy(0x84, 0, 2)
    elif address == 0x6635DC:
        copy(0, 0, 0x290)
        copy(0x290, 0x290, 8)
        copy(0x298, 0x298, 8)
        for target, start in (
            (0x2B1, 0x2E0),
            (0x2AC, 0x2D0),
            (0x2A8, 0x2D4),
            (0x2C0, 0x314),
            (0x2C4, 0x318),
            (0x3EC, 0x440),
        ):
            copy(target, start, 4)
        for target, start in (
            (0x2B0, 0x30A),
            (0x2B6, 0x30D),
            (0x2B5, 0x31F),
            (0x2B8, 0x309),
            (0x2B7, 0x308),
            (0x2B9, 0x30E),
            (0x2BA, 0x30F),
            (0x2BB, 0x310),
            (0x2BC, 0x311),
            (0x2C8, 0x31D),
            (0x2C9, 0x31C),
            (0x3F0, 0x31E),
            (0x3F8, 0x444),
        ):
            copy(target, start, 1)
        r.write(out + 0x3F9, "<B", 0)
        r.write(out + 0x400, "<Q", vendor_entry(r, r.read(source + 0x31C, "<B")[0]))
        copy(0x2CC, 0x320, 0x120)
        db = r.read(0xC2E238, "<Q")[0] + 0x2C
        if not last_voltage(r, db, out + 0x3F4):
            r.write(out + 0x3F4, "<f", 1.0)
    else:
        raise ValueError("unknown beacon transfer entry")


def install_reference_pen_beacon_transfer(r):
    stats = dict(calls=0)

    def replace(uc, address, size, unused):
        args = [uc.reg_read(getattr(arm, "UC_ARM64_REG_X" + str(i))) for i in range(3)]
        if address == 0x64B4C4:
            uc.reg_write(arm.UC_ARM64_REG_X0, vendor_entry(r, args[0]))
        elif address == 0x69C094:
            uc.reg_write(arm.UC_ARM64_REG_X0, last_voltage(r, *args[:2]))
        else:
            run_beacon_transfer(r, address, *args)
        stats["calls"] += 1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    for address in (0x663544, 0x6635C8, 0x6635DC, 0x64B4C4, 0x69C094):
        r.uc.hook_add(UC_HOOK_CODE, replace, begin=address, end=address)
    return stats

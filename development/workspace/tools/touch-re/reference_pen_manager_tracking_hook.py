"""Manager tracking report retention and interpolation angle transfer."""

from unicorn import UC_HOOK_CODE, arm64_const as arm


def run_manager_tracking(r, address, args):
    obj, source, enabled = args[:3]
    if address == 0x5EAE3C:
        r.uc.mem_write(source, bytes(r.uc.mem_read(obj + 0x110, 2)))
        r.uc.mem_write(enabled, bytes(r.uc.mem_read(obj + 0x112, 2)))
        return
    get = lambda offset, fmt: r.read(obj + offset, fmt)[0]
    bits = r.read(source + 1, "<B")[0]
    reset = False
    if not enabled & 1:
        count = get(0x128, "<i")
        if count >= 1:
            r.write(obj + 0x128, "<i", count - 1)
            reset = count == 1
    elif bits & 1:
        r.write(obj + 0x134, "<B", 1)
        r.write(obj + 0x128, "<I", 10)
        r.uc.mem_write(obj + 0x12C, bytes(r.uc.mem_read(source + 4, 8)))
        run_manager_tracking(r, 0x5EAE3C, [obj + 0x16D0, obj + 0x138, obj + 0x136])
        state = get(0x13C, "<I")
        flag = (
            bits
            if bits in (1, 3)
            else 0x19
            if state == 3
            else 9
            if state == 1
            else None
        )
        if flag is not None:
            r.write(obj + 0x135, "<B", flag)
    else:
        reset = bits == 0
    if reset:
        r.write(obj + 0x134, "<H", 0)
        r.write(obj + 0x128, "<QI", 0xFFFFFFFFFFFFFFFF, 0xFFFFFFFF)
        r.write(obj + 0x136, "<I", 0)


def install_reference_pen_manager_tracking(r):
    stats = dict(calls=0)

    def replace(uc, address, size, unused):
        args = [uc.reg_read(getattr(arm, "UC_ARM64_REG_X" + str(i))) for i in range(3)]
        run_manager_tracking(r, address, args)
        stats["calls"] += 1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    for address in (0x36560C, 0x5EAE3C):
        r.uc.hook_add(UC_HOOK_CODE, replace, begin=address, end=address)
    return stats

"""Bounded recent-pen lookup, identity filtering and final-report identity state."""

from unicorn import UC_HOOK_CODE, arm64_const as arm


def run_identity(r, address, args):
    obj = args[0]
    get = lambda p, fmt: r.read(p, fmt)[0]

    def entries(recent):
        count = get(recent + 0x1A, "<B")
        if count > 8:
            raise ValueError("recent pen count exceeds eight-entry private layout")
        return range(count)

    if address == 0x6876A0:
        r.write(obj + 0x134, "<B", args[1] & 255)
    elif address == 0x687964:
        previous = get(obj + 0x164, "<I")
        current = args[1] & 0xFFFFFFFF
        r.write(
            obj + 0x164, "<IB", current, int((current - previous) & 0xFFFFFFFF > 45)
        )
    elif address == 0x69CE28:
        r.write(obj, "<B", 255)
    elif address == 0x69CE34:
        return int(get(obj, "<B") == 255)
    elif address == 0x69C2D4:
        r.write(obj + 0x116, "<B", 0)
        r.write(obj + 0x108, "<B", 255)
    elif address == 0x69C134:
        for i in entries(obj):
            if get(obj + 0x30 + i * 29, "<B") == args[1] & 255:
                return get(obj + 0x1D + i * 29, "<I")
        return 0
    elif address == 0x69C2E4:
        identity, pending = args[1] & 0xFFFFFFFF, args[2] & 1
        value = 0
        for i in entries(obj):
            entry = obj + 0x1D + i * 29
            if get(entry, "<I") == identity:
                value = identity if get(entry + 28, "<B") == 1 else 0
                break
        r.write(obj + 8, "<I", value)
        if not pending:
            r.write(obj + 4, "<I", value)
    elif address == 0x367218:
        identity = args[1] & 0xFFFFFFFF
        history = get(obj + 0x34F8, "<Q")
        recent = history + 0x2C
        old, last = r.read(history + 0x30, "<2I")
        if old == identity:
            return
        count = get(obj, "<B")
        if count > 9:
            raise ValueError("pen report count outside nine-report layout")
        contacts = sum(bool(get(obj + 5 + i * 32, "<B") & 2) for i in range(count))
        if count and not contacts:
            if last == old:
                return
            if old:
                r.write(obj + count * 32 - 27, "<B", 0)
            run_identity(r, 0x69C2E4, [recent, last, 0])
            return
        if identity == 0xFFFFFFFF:
            return
        if last != identity:
            run_identity(r, 0x69C2E4, [recent, identity, 1])
        if not contacts or contacts == count or get(obj + 5, "<B") != 1:
            return
        run_identity(r, 0x69C2E4, [recent, identity, 0])
        for i in range(count):
            r.write(obj + 0x1C + i * 32, "<I", identity)
        run_identity(r, 0x69C2E4, [recent, identity, 0])
    elif address == 0x361D64:
        history = get(obj + 0x34F8, "<Q")
        local = get(obj + 0x47C, "<B")
        if local != 255:
            identity = run_identity(r, 0x69C134, [history + 0x2C, local]) or 0xFFFFFFFF
        else:
            identity = 0xFFFFFFFF
            if (
                get(obj + 0x1B60, "<B")
                and get(history + 0x168, "<B")
                and not get(obj + 0x2C2, "<B")
            ):
                identity = 0 if get(history + 0x134, "<B") == 255 else 0xFFFFFFFF
            pen = get(obj + 0x474, "<I")
            if pen:
                if get(obj + 0x4EB, "<B") and (
                    get(obj + 0x4EA, "<B") or get(obj + 0x1B60, "<B")
                ):
                    r.write(obj + 0x3508, "<I", 2)
                index = get(history + 0x47, "<B")
                if index >= 8:
                    raise ValueError("current pen index outside eight-entry layout")
                r.write(obj + 0x47C, "<B", get(history + 0x5C + index * 29, "<B"))
                r.write(obj + 0x4E9, "<B", get(history + 0x65 + index * 29, "<B"))
                identity = pen
        run_identity(r, 0x367218, [obj, identity])
    else:
        raise ValueError("unsupported manager identity entry")


def install_reference_pen_manager_identity(r):
    stats = dict(calls=0)

    def replace(uc, address, size, unused):
        args = [uc.reg_read(getattr(arm, "UC_ARM64_REG_X" + str(i))) for i in range(3)]
        value = run_identity(r, address, args)
        if value is not None:
            uc.reg_write(arm.UC_ARM64_REG_X0, value)
        stats["calls"] += 1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    for address in (
        0x6876A0,
        0x687964,
        0x69CE28,
        0x69CE34,
        0x69C2D4,
        0x69C134,
        0x69C2E4,
        0x367218,
        0x361D64,
    ):
        r.uc.hook_add(UC_HOOK_CODE, replace, begin=address, end=address)
    return stats

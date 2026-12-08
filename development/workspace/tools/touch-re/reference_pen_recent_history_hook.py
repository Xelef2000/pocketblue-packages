"""Recent-pen identity cache and protocol/local-ID transitions.

Eight private entries are retained. Time and random values must come from explicit
runtime providers; new-ID allocation is rejected without such providers.
"""

from unicorn import UC_HOOK_CODE, arm64_const as arm


def run_recent(r, address, args):
    get = lambda p, fmt: r.read(p, fmt)[0]
    obj = args[0]

    def count():
        value = get(obj + 0x1A, "<B")
        if value > 8:
            raise ValueError("recent pen cache exceeds eight entries")
        return value

    def clock():
        if "time" not in r.callbacks:
            raise ValueError("recent pen history requires an explicit clock")
        return r.callbacks["time"](0)

    if address == 0x64B42C:
        identifier, vendor_pointer, calculation_pointer = args[:3]
        vendor, calculation = 0, 62
        for i in range(49):
            p = 0x2A3798 + i * 8
            low, high = r.read(p, "<2B")
            if low <= (identifier & 0xFFFFFFFF) >> 25 <= high:
                vendor, calculation = get(p + 2, "<H"), get(p + 4, "<B")
                break
        r.write(vendor_pointer, "<H", vendor)
        r.write(calculation_pointer, "<B", calculation)
    elif address == 0x69B534:
        vendor, kind = args[1] & 255, args[2] & 65535
        if get(obj + 0x118, "<B") != vendor or get(obj + 0x114, "<H") != kind:
            r.write(obj + 0x118, "<B", vendor)
            r.write(obj + 0x114, "<H", kind)
            r.write(obj + 12, "<I", (get(obj + 12, "<I") + 1) & 0xFFFFFFFF)
    elif address == 0x69B400:
        index = get(obj + 0x1B, "<B")
        if index >= 8:
            raise ValueError("selected recent pen outside eight-entry layout")
        entry = obj + 0x1D + index * 29
        if args[1] & 1:
            r.write(entry + 28, "<B", 1)
        if get(entry + 28, "<B") != 1:
            r.write(entry + 19, "<B", 255)
            return
        now = clock()
        used = [
            get(obj + 0x30 + i * 29, "<B")
            for i in range(count())
            if get(obj + 0x30 + i * 29, "<B") != 255
            and float(get(obj + 0x31 + i * 29, "<q") - now) < 1209600.0
        ]
        pending, local = get(obj + 0x108, "<B"), get(entry + 19, "<B")
        allocate = pending == 255 and local == 255
        counter = 0x110
        if pending != 255 and pending != local:
            if pending in used:
                allocate = True
                counter = 0x10C
            else:
                local = pending
        if allocate:
            free = [i for i in range(8) if i not in used]
            if not free:
                raise ValueError("native local-ID allocation has no free slot")
            if not all(name in r.callbacks for name in ("rand", "srand")):
                raise ValueError(
                    "local-ID allocation requires explicit random providers"
                )
            initialized = get(0xC2E988, "<Q")
            if not get(initialized, "<B"):
                r.callbacks["srand"](clock() & 0xFFFFFFFF)
                r.write(initialized, "<B", 1)
            random = r.callbacks["rand"]() & 0xFFFFFFFF
            if random >= 0x80000000:
                random -= 0x100000000
            local = free[(random & 0xFFFFFFFFFFFFFFFF) % len(free)]
            r.write(obj + counter, "<I", (get(obj + counter, "<I") + 1) & 0xFFFFFFFF)
        r.write(obj + 0x108, "<B", 255)
        for i in range(count()):
            if get(obj + 0x30 + i * 29, "<B") == local:
                r.write(obj + 0x30 + i * 29, "<B", 255)
                break
        r.write(entry + 19, "<B", local)
    elif address in (0x69B190, 0x687684):
        identity, protocol = args[1] & 0xFFFFFFFF, args[2] & 0xFFFFFFFF
        if address == 0x687684:
            r.write(obj + 0x28, "<B", int(identity != 0))
            if identity:
                run_recent(r, 0x69B190, [obj + 0x2C, identity, protocol])
            return
        size = count()
        index = next(
            (i for i in range(size) if get(obj + 0x1D + i * 29, "<I") == identity), 255
        )
        new_protocol = get(obj + 0x116, "<B")
        r.write(obj + 0x116, "<B", 0)
        if get(obj, "<I") == identity:
            if new_protocol:
                if index >= 8:
                    raise ValueError("current pen identity missing from private cache")
                if get(obj + 0x39 + index * 29, "<B") == 0:
                    run_recent(r, 0x69B400, [obj, 1])
            return
        if index == 255:
            if not protocol and not new_protocol:
                return
            if size < 8:
                index = size
                size += 1
                r.write(obj + 0x1A, "<B", size)
            else:
                index = get(obj + 0x1C, "<B")
                if index >= 8:
                    raise ValueError("eviction index outside eight-entry layout")
                r.uc.mem_write(obj + 0x1D + index * 29, bytes(29))
            r.write(obj + 0x2F + index * 29, "<B", 0)
            for i in range(size):
                age = get(obj + 0x2F + i * 29, "<B")
                if age < size:
                    r.write(obj + 0x2F + i * 29, "<B", age + 1)
                    if age + 1 == size:
                        r.write(obj + 0x1C, "<B", i)
            r.write(obj + 0x1B, "<B", index)
            r.write(obj + 0x1D + index * 29, "<I", identity)
            r.write(obj + 0x39 + index * 29, "<B", 0)
        else:
            age = get(obj + 0x2F + index * 29, "<B")
            r.write(obj + 0x2F + index * 29, "<B", 0)
            for i in range(size):
                other = get(obj + 0x2F + i * 29, "<B")
                if other < age:
                    r.write(obj + 0x2F + i * 29, "<B", other + 1)
                    if other + 1 == size:
                        r.write(obj + 0x1C, "<B", i)
            r.write(obj + 0x1B, "<B", index)
        entry = obj + 0x1D + index * 29
        # The native byte-sized vendor temporary is widened to a 16-bit field.
        vendor, kind = 62, 0
        for i in range(49):
            p = 0x2A3798 + i * 8
            low, high = r.read(p, "<2B")
            if low <= identity >> 25 <= high:
                vendor, kind = get(p + 4, "<B"), get(p + 2, "<H")
                break
        r.write(entry + 4, "<2H", vendor, kind)
        run_recent(r, 0x69B400, [obj, int(new_protocol != 0)])
        r.write(entry + 20, "<q", clock())
        r.write(obj, "<I", identity)
        run_recent(r, 0x69B534, [obj, vendor, kind])
        r.write(obj + 16, "<I", (get(obj + 16, "<I") + 1) & 0xFFFFFFFF)
    else:
        raise ValueError("unsupported recent-pen history entry")


def install_reference_pen_recent_history(r):
    stats = dict(calls=0)

    def replace(uc, address, size, unused):
        run_recent(
            r,
            address,
            [uc.reg_read(getattr(arm, "UC_ARM64_REG_X" + str(i))) for i in range(3)],
        )
        stats["calls"] += 1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    for address in (0x64B42C, 0x69B534, 0x69B400, 0x69B190, 0x687684):
        r.uc.hook_add(UC_HOOK_CODE, replace, begin=address, end=address)
    return stats

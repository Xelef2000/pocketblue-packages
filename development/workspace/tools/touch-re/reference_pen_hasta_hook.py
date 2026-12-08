"""Private ABI adapter for Hasta messages and no-detection handling."""

from unicorn import UC_HOOK_CODE, arm64_const as arm
from pen_hasta_digital import HastaDigital


def run_hasta(r, obj, output, source=None):
    cfg = r.read(obj + 0xC0, "<Q")[0]
    state = HastaDigital(bytes(r.uc.mem_read(obj, 0xD0)), r.read(cfg, "<2H"))
    initial = bytes(r.uc.mem_read(output, 0x18))
    if source is None:
        result = state.no_detection(initial)
    else:
        power, bit = r.read(source, "<2Q")
        count, mode, valid = r.read(source + 16, "<3B")
        cycle = r.read(source + 20, "<I")[0]
        if count > 8:
            raise ValueError("Unbounded Hasta bit count")
        bits = (
            bytes(r.uc.mem_read(bit, count))
            if valid and mode in (6, 7) and count
            else b""
        )
        powers = r.read(power, "<" + str(count) + "i") if bits else ()
        result = state.run(initial, bits, powers, count, mode, valid, cycle)
    r.uc.mem_write(obj, bytes(state.data))
    r.uc.mem_write(output, bytes(result))


def install_reference_pen_hasta(r):
    stats = dict(calls=0, messages=0, no_detection=0)

    def replace(uc, address, size, unused):
        args = [uc.reg_read(getattr(arm, "UC_ARM64_REG_X" + str(i))) for i in range(3)]
        run_hasta(r, *args[:2], args[2] if address == 0x687DA8 else None)
        stats["calls"] += 1
        stats["messages" if address == 0x687DA8 else "no_detection"] += 1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    for address in (0x687DA8, 0x68D518):
        r.uc.hook_add(UC_HOOK_CODE, replace, begin=address, end=address)
    return stats

from unicorn import UC_HOOK_CODE, arm64_const as arm
from pen_pressure_index import second_bin, pressure_index


def run_pressure_index(r, address, obj, output, raw, axis):
    if axis not in (0, 1):
        raise ValueError("invalid pressure axis")
    peak = r.read(obj + 0x18, "<B")[0]
    if address == 0x685570:
        cfg = r.read(obj + 0x40, "<Q")[0]
        first, last = r.read(cfg + 4, "<2B")
        mask = r.read(output + 0x34 + axis * 4, "<I")[0]
        powers = [r.read(raw + i * 0x30 + 4, "<I")[0] for i in range(16)]
        power, index = second_bin(peak, first, last, mask, powers)
        r.write(obj + 0x14, "<I", power)
        r.write(obj + 0x19, "<B", index)
    elif not r.read(obj + 8, "<I")[0] or not r.read(obj + 0x14, "<I")[0]:
        r.write(output, "<H", r.read(obj + 0x34 + axis * 2, "<H")[0])
    else:
        second = r.read(obj + 0x19, "<B")[0]
        table = bytes(r.uc.mem_read(r.read(0xC2E968, "<Q")[0], 120))
        powers = [r.read(raw + i * 0x30 + 4, "<I")[0] for i in range(16)]
        value = pressure_index(peak, second, powers, table)
        r.write(output, "<HB", value, peak)
        r.write(obj + 0x34 + axis * 2, "<H", value)


def install_reference_pen_pressure_index(r):
    stats = dict(calls=0, second=0, index=0)

    def replace(uc, address, size, unused):
        run_pressure_index(
            r,
            address,
            *(
                uc.reg_read(reg)
                for reg in (
                    arm.UC_ARM64_REG_X0,
                    arm.UC_ARM64_REG_X1,
                    arm.UC_ARM64_REG_X2,
                    arm.UC_ARM64_REG_X3,
                )
            ),
        )
        stats["calls"] += 1
        stats["second" if address == 0x685570 else "index"] += 1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    for address in (0x685570, 0x685660):
        r.uc.hook_add(UC_HOOK_CODE, replace, begin=address, end=address)
    return stats

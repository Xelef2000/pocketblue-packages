from unicorn import UC_HOOK_CODE, arm64_const as arm
from pen_process_reset import reset_processing
from reference_pen_legacy_input_hook import run_legacy_input


def run_process_reset(r, obj, output):
    data = bytearray(r.uc.mem_read(obj, 0x169A))
    result = bytearray(r.uc.mem_read(output, 0x180))
    reset_processing(data, result, bytes(r.uc.mem_read(0x12A678, 8)))
    r.uc.mem_write(obj, bytes(data))
    r.uc.mem_write(output, bytes(result))


def run_no_detection(r, obj, output, source, scratch):
    r.write(output + 0xA0, "<I", 0xFFFFFFFF)
    mode = r.read(source + 0x18, "<B")[0]
    if mode == 3:
        r.uc.mem_write(scratch, bytes(0x28))
        state = r.read(obj + 0x68, "<I")[0]
        r.write(
            scratch,
            "<2Q2B",
            obj + 0x28,
            source + 0x558,
            int(state not in (2, 3, 4)),
            r.read(source + 0xB8, "<B")[0],
        )
        run_legacy_input(r, obj + 0xE18, scratch + 0x18, scratch)
        for target, origin, size in (
            (0xB8, 4, 4),
            (0xDC, 8, 2),
            (0x1C, 0, 4),
            (0x174, 12, 4),
        ):
            r.uc.mem_write(
                output + target, bytes(r.uc.mem_read(scratch + 0x18 + origin, size))
            )
    elif mode == 7:
        run_process_reset(r, obj, output)
    else:
        contact = 2
        if mode == 5:
            r.write(output + 0xE4, "<H", 0x100)
            r.write(output + 0x74, "<H", 0)
            signals = [
                r.read(source + base + off * 4, "<I")[0]
                for base in (0xB58, 0xB98)
                for off in range(7)
            ]
            contact = 0 if any(signals) else 2
        r.write(output + 0xD8, "<I", contact)


def install_reference_pen_process_reset(r):
    scratch = r.alloc(0x28)
    stats = dict(calls=0, resets=0, no_detection=0)

    def replace(uc, address, size, unused):
        obj, output, source = [
            uc.reg_read(reg)
            for reg in (arm.UC_ARM64_REG_X0, arm.UC_ARM64_REG_X1, arm.UC_ARM64_REG_X2)
        ]
        if address == 0x68263C:
            run_process_reset(r, obj, output)
            stats["resets"] += 1
        else:
            run_no_detection(r, obj, output, source, scratch)
            stats["no_detection"] += 1
        stats["calls"] += 1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    for address in (0x68263C, 0x681CEC):
        r.uc.hook_add(UC_HOOK_CODE, replace, begin=address, end=address)
    return stats

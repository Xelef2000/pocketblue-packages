from unicorn import UC_HOOK_CODE, arm64_const as arm
from pen_blackprint import BlackPrint


def run_blackprint(r, obj, output, source):
    incoming = bytes(r.uc.mem_read(source, 0x2D0))
    threshold_ptr, signal_ptr, peak_ptr, second_ptr, roi_ptr, power_ptr = r.read(
        source, "<6Q"
    )
    roi = tuple(r.read(roi_ptr, "<4B"))
    peaks = tuple(r.read(peak_ptr, "<2B"))
    signal_pointers = r.read(signal_ptr, "<2Q")
    lengths = [
        max(roi[axis * 2 : axis * 2 + 2] + (peaks[axis],)) + 1 for axis in range(2)
    ]
    signals = [
        r.read(pointer, "<" + str(n) + "I")
        for pointer, n in zip(signal_pointers, lengths)
    ]
    cfg = r.read(obj + 8, "<Q")[0]
    model = BlackPrint(
        bytes(r.uc.mem_read(obj, 0x20)),
        bytes(r.uc.mem_read(cfg, 0x200)),
        roi,
        r.read(threshold_ptr, "<2I"),
        signals,
        peaks,
        r.read(second_ptr, "<2B"),
        (r.read(power_ptr, "<I")[0], r.read(power_ptr + 8, "<I")[0]),
        bytes(r.uc.mem_read(r.read(source + 0x2C0, "<Q")[0], 0x600)),
    )
    result = bytearray(r.uc.mem_read(output, 2))
    model.update(incoming, result)
    r.uc.mem_write(obj, bytes(model.data))
    r.uc.mem_write(output, bytes(result))


def install_reference_pen_blackprint(r):
    stats = dict(calls=0)

    def replace(uc, address, size, unused):
        run_blackprint(
            r,
            *(
                uc.reg_read(reg)
                for reg in (
                    arm.UC_ARM64_REG_X0,
                    arm.UC_ARM64_REG_X1,
                    arm.UC_ARM64_REG_X2,
                )
            ),
        )
        stats["calls"] += 1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    r.uc.hook_add(UC_HOOK_CODE, replace, begin=0x6623DC, end=0x6623DC)
    return stats

from unicorn import UC_HOOK_CODE, arm64_const as arm
from pen_pressure_helpers import prepare_pressure, handle_pressure
from pen_antenna_region import region_index


def run_pressure_helper(r, address, obj, process, digital, target=0, source=0):
    data = bytearray(r.uc.mem_read(obj, 0x169A))
    output = bytearray(r.uc.mem_read(process, 0x180))
    if address == 0x682DA4:
        cfg = r.read(obj + 8, "<Q")[0]
        axis = r.read(cfg + 0x44, "<I")[0]
        if axis not in (0, 1):
            raise ValueError("invalid pressure axis")
        counts = r.read(r.read(0xC2E258, "<Q")[0], "<2H")
        if max(counts) > 256:
            raise ValueError("unbounded pressure topology")
        pointers = r.read(r.read(0xC2E970, "<Q")[0], "<2Q")
        regions = [
            list(r.uc.mem_read(ptr, n)) if n else [] for ptr, n in zip(pointers, counts)
        ]
        incoming = bytes(r.uc.mem_read(source, 0x1348))
        region = region_index(axis, incoming[0x12E0 + axis], counts, regions)
        result = bytearray(r.uc.mem_read(target, 0x460))
        prepare_pressure(
            data,
            output,
            bytes(r.uc.mem_read(digital, 0x34)),
            incoming,
            result,
            region,
            source,
        )
        r.uc.mem_write(target, bytes(result))
    elif address == 0x683034:
        result = bytearray(r.uc.mem_read(digital, 0xC8))
        handle_pressure(data, output, result)
        r.uc.mem_write(obj, bytes(data))
        r.uc.mem_write(process, bytes(output))
        r.uc.mem_write(digital, bytes(result))
    else:
        raise ValueError("unknown pressure helper")


def install_reference_pen_pressure_helpers(r):
    stats = dict(calls=0, prepare=0, handle=0)

    def replace(uc, address, size, unused):
        run_pressure_helper(
            r,
            address,
            *(uc.reg_read(getattr(arm, "UC_ARM64_REG_X" + str(i))) for i in range(5)),
        )
        stats["calls"] += 1
        stats["prepare" if address == 0x682DA4 else "handle"] += 1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    for address in (0x682DA4, 0x683034):
        r.uc.hook_add(UC_HOOK_CODE, replace, begin=address, end=address)
    return stats

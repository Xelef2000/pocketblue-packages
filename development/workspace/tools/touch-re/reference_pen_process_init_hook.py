from unicorn import UC_HOOK_CODE, arm64_const as arm
from pen_process_init import initialize


def run_initialize(r, obj, output, source):
    data = bytearray(r.uc.mem_read(obj, 0x1568))
    incoming = bytearray(r.uc.mem_read(source, 0x12F0))
    result = bytearray(r.uc.mem_read(output, 0x180))
    cfg = bytes(r.uc.mem_read(r.read(obj, "<Q")[0], 0x70))
    enabled = bytes(r.uc.mem_read(r.read(obj + 0x1558, "<Q")[0], 2))
    tables = [
        list(r.uc.mem_read(ptr, max(incoming[7 + axis * 2 : 9 + axis * 2]) + 1))
        for axis, ptr in enumerate(r.read(obj + 0x1538, "<2Q"))
    ]
    counts = r.read(r.read(0xC2E258, "<Q")[0], "<2H")
    if max(counts) > 256:
        raise ValueError("unbounded physical topology")
    pointers = r.read(r.read(0xC2E970, "<Q")[0], "<2Q")
    regions = [
        list(r.uc.mem_read(ptr, count)) if count else []
        for ptr, count in zip(pointers, counts)
    ]
    initialize(data, incoming, result, cfg, enabled, tables, counts, regions, source)
    r.uc.mem_write(obj, bytes(data))
    r.uc.mem_write(source, bytes(incoming))
    r.uc.mem_write(output, bytes(result))


def install_reference_pen_process_init(r):
    stats = dict(calls=0)

    def replace(uc, address, size, unused):
        run_initialize(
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

    r.uc.hook_add(UC_HOOK_CODE, replace, begin=0x681AA4, end=0x681AA4)
    return stats

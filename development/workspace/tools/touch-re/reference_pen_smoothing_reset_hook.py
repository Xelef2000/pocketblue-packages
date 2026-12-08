from unicorn import UC_HOOK_CODE, arm64_const as arm
from pen_smoothing_reset import initial_matrices, smoothing_scalars


def initialize_kalman(r, obj):
    for off, fmt, values in (
        (0x1D0, "<2I", (0, 0)),
        (0x1D8, "<Q", (0,)),
        (0x1F0, "<2Q", (0, 0)),
        (0x1E0, "<B", (0,)),
    ):
        r.write(obj + off, fmt, *values)
    base = obj + 0xC0

    def allocate(size):
        allocation = r.alloc(size + 16)
        pointer = (allocation + 16) & ~15
        r.write(pointer - 8, "<Q", allocation)
        return pointer

    for offset, (rows, cols, values) in initial_matrices().items():
        ptr, old_rows, old_cols = r.read(base + offset, "<3Q")
        if (old_rows, old_cols) != (rows, cols):
            ptr = allocate(rows * cols * 8)
        if not ptr:
            raise ValueError("Null initialized Kalman matrix")
        r.write(base + offset, "<3Q", ptr, rows, cols)
        r.write(ptr, "<" + str(rows * cols) + "d", *values)
    r.write(base + 0xA8, "<2Q", 2, 4)
    r.write(base + 0xC8, "<Q", 0)
    r.write(base + 0xD0, "<B", 0)
    for offset in (0xF0, 0x100):
        ptr, count = r.read(base + offset, "<2Q")
        if count != 4:
            ptr = allocate(32)
        if not ptr:
            raise ValueError("Null initialized Kalman vector")
        r.write(base + offset, "<2Q", ptr, 4)


def run_smoothing_reset(r, obj):
    r.uc.mem_write(obj, bytes(smoothing_scalars(r.uc.mem_read(obj, 0x250))))
    initialize_kalman(r, obj)


def install_reference_pen_smoothing_reset(r):
    stats = dict(calls=0, initializations=0)

    def replace(uc, address, size, unused):
        obj = uc.reg_read(arm.UC_ARM64_REG_X0)
        if address == 0x649AA4:
            initialize_kalman(r, obj)
            stats["initializations"] += 1
        else:
            run_smoothing_reset(r, obj)
        stats["calls"] += 1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    for address in (0x649AA4, 0x649ED4):
        r.uc.hook_add(UC_HOOK_CODE, replace, begin=address, end=address)
    return stats

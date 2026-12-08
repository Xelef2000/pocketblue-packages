"""Private ABI adapter for complete owned pen tracking."""

from unicorn import UC_HOOK_CODE, arm64_const as arm
from pen_track_manager import TrackManager


def run_track(r, obj, output, source, current):
    buffers, config = r.read(obj, "<2Q")
    state = TrackManager(
        bytes(r.uc.mem_read(obj, 0x48)), bytes(r.uc.mem_read(config, 0x30))
    )
    current_data = bytearray(r.uc.mem_read(current, 0xC8))
    allocated = []

    def allocate():
        pointer = r.read(buffers + 0xC80, "<Q")[0]
        if not pointer:
            r.write(
                buffers + 0xC88,
                "<I",
                (r.read(buffers + 0xC88, "<I")[0] + 1) & 0xFFFFFFFF,
            )
            return None
        r.write(buffers + 0xC80, "<Q", r.read(pointer + 0x18, "<Q")[0])
        r.write(pointer + 0x18, "<Q", 0)
        allocated.append(pointer)
        return bytearray(r.uc.mem_read(pointer, 0xC8))

    result, category, report = state.update(
        bytes(r.uc.mem_read(source, 0xB8)), current_data, allocate
    )
    r.uc.mem_write(obj, bytes(state.data))
    r.uc.mem_write(current, bytes(current_data))
    if category is not None:
        r.write(output, "<I", category)
    r.write(output + 8, "<Q", allocated[0] if report is not None else 0)
    if report is not None:
        r.uc.mem_write(allocated[0], bytes(report))
    return result


def install_reference_pen_track(r):
    stats = dict(calls=0, resets=0)

    def replace(uc, address, size, unused):
        args = [uc.reg_read(getattr(arm, "UC_ARM64_REG_X" + str(i))) for i in range(4)]
        if address == 0x620068:
            cfg = r.read(args[0] + 8, "<Q")[0]
            state = TrackManager(
                bytes(uc.mem_read(args[0], 0x48)), bytes(uc.mem_read(cfg, 0x30))
            )
            state.reset()
            uc.mem_write(args[0], bytes(state.data))
            stats["resets"] += 1
        else:
            uc.reg_write(arm.UC_ARM64_REG_X0, run_track(r, *args))
        stats["calls"] += 1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    for address in (0x6201C8, 0x620068):
        r.uc.hook_add(UC_HOOK_CODE, replace, begin=address, end=address)
    return stats

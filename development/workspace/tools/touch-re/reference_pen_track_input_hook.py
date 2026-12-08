from unicorn import UC_HOOK_CODE, arm64_const as arm
from pen_track_input import TrackInput
from reference_pen_track_hook import run_track


def run_track_input(r, obj, source, zero, output, current, scratch):
    cfg, scale = r.read(obj, "<2Q")
    display = r.read(obj + 0x20, "<Q")[0]
    offsets = r.read(obj + 0x16E0, "<Q")[0]
    split = r.read(obj + 0x1550, "<Q")[0]
    model = TrackInput(
        bytes(r.uc.mem_read(obj, 0x1708)),
        bytes(r.uc.mem_read(cfg, 0x280)),
        r.read(scale, "<B")[0],
        bytes(r.uc.mem_read(display, 0x58)),
        r.read(offsets, "<2f"),
        bytes(r.uc.mem_read(split, 0x90)),
    )
    source_data = bytes(r.uc.mem_read(source, 0x180))
    prepared = model.prepare(source_data, bytes(r.uc.mem_read(zero, 0x4D)))
    r.uc.mem_write(obj, bytes(model.data))
    r.uc.mem_write(scratch, bytes(prepared))
    result = run_track(r, obj + 0x1048, output, scratch, current)
    # Track manager owns an embedded region; preserve its updated bytes.
    model.data[:] = bytes(r.uc.mem_read(obj, 0x1708))
    model.finish(source_data)
    r.uc.mem_write(obj, bytes(model.data))
    return result


def install_reference_pen_track_input(r):
    stats = dict(calls=0)
    scratch = r.alloc(0xB8)

    def replace(uc, address, size, unused):
        args = [uc.reg_read(getattr(arm, "UC_ARM64_REG_X" + str(i))) for i in range(5)]
        result = run_track_input(r, *args, scratch)
        stats["calls"] += 1
        uc.reg_write(arm.UC_ARM64_REG_X0, result)
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    r.uc.hook_add(UC_HOOK_CODE, replace, begin=0x5F3420, end=0x5F3420)
    return stats

"""Private whole-report-manager ABI adapter; native allocator is not called."""

from unicorn import UC_HOOK_CODE, arm64_const as arm
from pen_report_manager import ReportManager


def run_report_manager(r, obj, output, head, pending, current, enabled):
    cfg = r.read(obj + 0x28, "<Q")[0]
    manager = ReportManager(
        bytes(r.uc.mem_read(obj, 0x60)), bytes(r.uc.mem_read(cfg, 0x90))
    )
    nodes = {}

    def chain(pointer):
        result = []
        seen = set()
        while pointer:
            if pointer in seen:
                raise ValueError("Cyclic report chain")
            seen.add(pointer)
            if pointer not in nodes:
                nodes[pointer] = bytearray(r.uc.mem_read(pointer, 0xC8))
            result.append(nodes[pointer])
            pointer = r.read(pointer + 0x18, "<Q")[0]
        return result

    reports = chain(head)
    waiting = chain(pending)
    current_data = nodes.get(current)
    if current_data is None:
        current_data = bytearray(r.uc.mem_read(current, 0xC8))
    data, freed = manager.update(
        bytes(r.uc.mem_read(output, 0x1D0)),
        reports,
        waiting,
        current_data,
        bool(enabled & 1),
    )
    r.uc.mem_write(obj, bytes(manager.data))
    r.uc.mem_write(output, bytes(data))
    pointers = {id(data): ptr for ptr, data in nodes.items()}
    buffer_manager = r.read(obj, "<Q")[0]
    for data in freed:
        ptr = pointers[id(data)]
        free_head = r.read(buffer_manager + 0xC80, "<Q")[0]
        r.write(ptr + 0x18, "<Q", free_head)
        r.write(buffer_manager + 0xC80, "<Q", ptr)


def install_reference_pen_report_manager(r):
    stats = dict(calls=0)

    def replace(uc, address, size, unused):
        args = [uc.reg_read(getattr(arm, "UC_ARM64_REG_X" + str(i))) for i in range(6)]
        run_report_manager(r, *args)
        stats["calls"] += 1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    r.uc.hook_add(UC_HOOK_CODE, replace, begin=0x5ED408, end=0x5ED408)
    return stats

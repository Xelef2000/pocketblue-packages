"""Private ABI bridge for the owned suspension queue."""

from dataclasses import dataclass
from unicorn import UC_HOOK_CODE, arm64_const as arm
from pen_suspension import SuspensionManager


@dataclass
class Report:
    address: int
    window: int
    category: int


def run_suspension(r, obj, incoming, output):
    def chain(pointer):
        reports = []
        seen = set()
        while pointer:
            if pointer in seen:
                raise ValueError("cyclic suspension report chain")
            seen.add(pointer)
            reports.append(
                Report(
                    pointer,
                    r.read(pointer + 0x98, "<I")[0],
                    r.read(pointer + 0xA8, "<I")[0],
                )
            )
            pointer = r.read(pointer + 0x18, "<Q")[0]
        return reports

    old_head, old_tail = r.read(obj + 8, "<2Q")
    r.write(output, "<Q", 0)
    if not incoming:
        return 0
    pending, arriving = chain(old_head), chain(incoming)
    if {n.address for n in pending} & {n.address for n in arriving}:
        raise ValueError("overlapping suspension report chains")
    manager = SuspensionManager(pending)
    outbound, first = manager.update(arriving)
    r.write(old_tail, "<Q", incoming)
    for report in pending + arriving:
        r.write(report.address + 0x98, "<I", report.window)
    r.write(output, "<Q", first.address if first is not None else 0)
    r.write(
        obj + 8,
        "<2Q",
        manager.pending[0].address if manager.pending else 0,
        arriving[-1].address + 0x18 if manager.pending else obj + 8,
    )
    return outbound[0].address if outbound else 0


def install_reference_pen_suspension(r):
    stats = dict(calls=0)

    def replace(uc, address, size, unused):
        args = [uc.reg_read(getattr(arm, "UC_ARM64_REG_X" + str(i))) for i in range(3)]
        result = run_suspension(r, *args)
        stats["calls"] += 1
        uc.reg_write(arm.UC_ARM64_REG_X0, result)
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    r.uc.hook_add(UC_HOOK_CODE, replace, begin=0x5F7130, end=0x5F7130)
    return stats

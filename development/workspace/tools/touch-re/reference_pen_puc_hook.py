from unicorn import UC_HOOK_CODE, arm64_const as arm
from pen_puc import update_puc


def run_puc(r, obj, source):
    data = bytearray(r.uc.mem_read(obj, 0xD68))
    incoming = bytearray(r.uc.mem_read(source, 0x408))
    config = r.read(obj + 0x110, "<Q")[0]
    update_puc(data, incoming, r.read(config + 0x4E1, "<B")[0])
    r.uc.mem_write(obj, bytes(data))
    r.uc.mem_write(source, bytes(incoming))


def install_reference_pen_puc(r):
    stats = dict(calls=0)

    def replace(uc, address, size, unused):
        run_puc(r, uc.reg_read(arm.UC_ARM64_REG_X0), uc.reg_read(arm.UC_ARM64_REG_X1))
        stats["calls"] += 1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    r.uc.hook_add(UC_HOOK_CODE, replace, begin=0x666EBC, end=0x666EBC)
    return stats

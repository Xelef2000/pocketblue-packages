from unicorn import UC_HOOK_CODE, arm64_const as arm
from pen_ls_transfer import create_aux, store_aux


def run_ls_transfer(r, address, args):
    if address == 0x66DF58:
        obj, coords, aux, source, output, centers, alternate, force = args
        data = bytearray(r.uc.mem_read(aux, 0xE78))
        raw = r.read(source + 0x290, "<Q")[0]
        create_aux(
            bytes(r.uc.mem_read(obj, 0xD68)),
            bytes(r.uc.mem_read(coords, 0x50)),
            data,
            bytes(r.uc.mem_read(source, 0x408)),
            bytes(r.uc.mem_read(output, 0x128)),
            bytes(r.uc.mem_read(centers, 2)),
            bytes(r.uc.mem_read(alternate, 2)),
            force,
            bytes(r.uc.mem_read(raw, 0x600)),
        )
        r.uc.mem_write(aux, bytes(data))
    else:
        obj, aux, source, output, enabled = args[:5]
        data = bytearray(r.uc.mem_read(obj, 0xD68))
        incoming = bytes(r.uc.mem_read(source, 0x408))
        result = bytearray(r.uc.mem_read(output, 0x128))
        raw = r.read(source + 0x290, "<Q")[0]
        dft = bytearray(r.uc.mem_read(raw, 0x600))
        store_aux(
            data,
            bytes(r.uc.mem_read(aux, 0xE78)),
            incoming,
            result,
            bytes(r.uc.mem_read(enabled, 2)),
            dft,
        )
        for pointer, value in ((obj, data), (output, result), (raw, dft)):
            r.uc.mem_write(pointer, bytes(value))


def install_reference_pen_ls_transfer(r):
    stats = dict(calls=0, create=0, store=0)

    def replace(uc, address, size, unused):
        args = [uc.reg_read(getattr(arm, "UC_ARM64_REG_X" + str(i))) for i in range(8)]
        run_ls_transfer(r, address, args)
        stats["calls"] += 1
        stats["create" if address == 0x66DF58 else "store"] += 1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    for address in (0x66DF58, 0x66FFD8):
        r.uc.hook_add(UC_HOOK_CODE, replace, begin=address, end=address)
    return stats

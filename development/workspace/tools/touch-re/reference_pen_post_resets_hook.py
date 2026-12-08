"""Bounded reset ABI bridges, including report pool release and list headers."""

from unicorn import UC_HOOK_CODE, arm64_const as arm
from pen_post_resets import digital_reset, zero_force_reset, border_reset


def run_post_reset(r, address, obj):
    def free(buffers, pointer):
        if not pointer:
            raise ValueError("Null retained report")
        r.write(pointer + 0x18, "<Q", r.read(buffers + 0xC80, "<Q")[0])
        r.write(buffers + 0xC80, "<Q", pointer)

    def clear_list(offset, maximum):
        head = obj + offset
        first, last, count = r.read(head, "<3Q")
        if count > maximum:
            raise ValueError("Unbounded retained history")
        if count:
            r.write(head, "<3Q", head, head, 0)

    if address == 0x687AE8:
        r.uc.mem_write(obj, bytes(digital_reset(r.uc.mem_read(obj, 0xD0))))
    elif address == 0x64BAF8:
        for off, limit in ((0x10, 4), (0x28, 5), (0x40, 3)):
            clear_list(off, limit)
        r.uc.mem_write(obj, bytes(zero_force_reset(r.uc.mem_read(obj, 0x2F8))))
    elif address == 0x65E884:
        clear_list(8, 4096)
        clear_list(0x20, 4096)
        r.write(obj + 0x38, "<B", 0)
    elif address == 0x5F724C:
        buffers = r.read(obj, "<Q")[0]
        count = r.read(obj + 0x25, "<B")[0]
        if count > 2:
            raise ValueError("Unbounded buffered border reports")
        for i in range(count):
            free(buffers, r.read(obj + 0x10 + i * 8, "<Q")[0])
        r.uc.mem_write(obj, bytes(border_reset(r.uc.mem_read(obj, 0x110))))
    elif address == 0x5F6FB4:
        buffers, pointer = r.read(obj, "<2Q")
        seen = set()
        while pointer:
            if pointer in seen or len(seen) >= 4096:
                raise ValueError("Invalid suspension queue")
            seen.add(pointer)
            next_pointer = r.read(pointer + 0x18, "<Q")[0]
            r.write(obj + 8, "<Q", next_pointer)
            free(buffers, pointer)
            pointer = next_pointer
        r.write(obj + 16, "<Q", obj + 8)
    else:
        raise ValueError("Unknown postprocessing reset")


def install_reference_pen_post_resets(r):
    stats = dict(calls=0)

    def replace(uc, address, size, unused):
        run_post_reset(r, address, uc.reg_read(arm.UC_ARM64_REG_X0))
        stats["calls"] += 1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    for address in (0x687AE8, 0x64BAF8, 0x65E884, 0x5F724C, 0x5F6FB4):
        r.uc.hook_add(UC_HOOK_CODE, replace, begin=address, end=address)
    return stats

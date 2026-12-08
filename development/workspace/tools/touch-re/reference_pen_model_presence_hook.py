"""Model availability lookup in initialized native map fixtures.

Construction/insertion is outside this bounded adapter's contract.
"""

from unicorn import UC_HOOK_CODE, arm64_const as arm


def find_node(r, node, key, fmt):
    visited = set()
    while node:
        if node in visited or len(visited) >= 1024:
            raise ValueError("invalid or oversized model tree")
        visited.add(node)
        current = r.read(node + 0x20, fmt)[0]
        if current == key:
            return node
        node = r.read(node + (8 if current < key else 0), "<Q")[0]
    return 0


def run_model_presence(r, address, obj, source):
    if address == 0x66AF80:
        enabled = r.read(r.read(0xC2E3C0, "<Q")[0], "<B")[0]
        if not enabled:
            return 0
        key = 4
    else:
        key = 0
    tree = r.read(obj + 0x28, "<Q")[0]
    model = find_node(r, r.read(tree + 8, "<Q")[0], key, "<i")
    if not model:
        if key == 0:
            raise ValueError("mid-screen model map must be initialized before lookup")
        return 0
    vendor = r.read(source + 0x2C8, "<B")[0]
    found = bool(find_node(r, r.read(model + 0x30, "<Q")[0], vendor, "<B"))
    if key == 0 and found:
        r.write(source + 0x3F9, "<B", 1)
    return int(found)


def install_reference_pen_model_presence(r):
    stats = dict(calls=0, mid_screen=0, border=0)

    def replace(uc, address, size, unused):
        value = run_model_presence(
            r,
            address,
            uc.reg_read(arm.UC_ARM64_REG_X0),
            uc.reg_read(arm.UC_ARM64_REG_X1),
        )
        if address == 0x66AF80:
            uc.reg_write(arm.UC_ARM64_REG_X0, value)
        stats["calls"] += 1
        stats["border" if address == 0x66AF80 else "mid_screen"] += 1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    for address in (0x666BA4, 0x66AF80):
        r.uc.hook_add(UC_HOOK_CODE, replace, begin=address, end=address)
    return stats

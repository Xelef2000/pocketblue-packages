"""Private graph/storage bridge for complete owned border processing."""

from unicorn import UC_HOOK_CODE, arm64_const as arm
from pen_border_flow import BorderFlow, Node


def run_border(r, obj, head, acquisition, bounds):
    buffers, config, first, second = r.read(obj, "<4Q")
    nodes = {}

    def load(pointer):
        if not pointer:
            return None
        if pointer not in nodes:
            if len(nodes) >= 4096:
                raise ValueError("Unbounded border graph")
            node = Node(pointer, bytes(r.uc.mem_read(pointer, 0xC8)))
            nodes[pointer] = node
            node.next = load(r.read(pointer + 0x18, "<Q")[0])
        return nodes[pointer]

    incoming, saved_first, saved_second = load(head), load(first), load(second)
    free_head = load(r.read(buffers + 0xC80, "<Q")[0])

    def allocate():
        nonlocal free_head
        node = free_head
        if node is None:
            r.write(
                buffers + 0xC88,
                "<I",
                (r.read(buffers + 0xC88, "<I")[0] + 1) & 0xFFFFFFFF,
            )
            return None
        free_head = node.next
        node.link(None)
        return node

    def free(node):
        nonlocal free_head
        node.link(free_head)
        free_head = node

    flow = BorderFlow(
        bytes(r.uc.mem_read(obj, 0x110)),
        bytes(r.uc.mem_read(config, 0x20)),
        saved_first,
        saved_second,
        allocate,
        free,
    )
    result = flow.update(incoming, acquisition, r.read(bounds, "<4i"))
    r.uc.mem_write(obj, bytes(flow.data))
    for pointer, node in nodes.items():
        r.uc.mem_write(pointer, bytes(node.data))
    r.write(buffers + 0xC80, "<Q", free_head.token if free_head else 0)
    return result.token if result else 0


def install_reference_pen_border_flow(r):
    stats = dict(calls=0)

    def replace(uc, address, size, unused):
        args = [uc.reg_read(getattr(arm, "UC_ARM64_REG_X" + str(i))) for i in range(4)]
        result = run_border(r, *args)
        stats["calls"] += 1
        uc.reg_write(arm.UC_ARM64_REG_X0, result)
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    r.uc.hook_add(UC_HOOK_CODE, replace, begin=0x5F73DC, end=0x5F73DC)
    return stats

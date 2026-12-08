"""Private scalar/list bridge for the owned zero-force postprocessor."""

import struct
from unicorn import UC_HOOK_CODE, arm64_const as arm
from pen_zero_force_post import ZeroForcePost
from reference_pen_pressure_curve_hook import coefficients


def histories(r, obj):
    result = []
    for offset, maximum in ((0x10, 4), (0x28, 5), (0x40, 3)):
        head = obj + offset
        pointer, tail, count = r.read(head, "<3Q")
        nodes, values = [], []
        while pointer != head:
            if len(nodes) >= maximum or pointer in nodes:
                raise ValueError("Invalid zero-force history")
            nodes.append(pointer)
            values.append(r.read(pointer + 16, "<H")[0])
            pointer = r.read(pointer, "<Q")[0]
        if len(nodes) != count or tail != (nodes[-1] if nodes else head):
            raise ValueError("Invalid zero-force history count/tail")
        result.append((nodes, values))
    return result


def run_zero_force(r, obj, source, output):
    data = bytearray(r.uc.mem_read(obj, 0x2F8))
    pressure, cfg = struct.unpack_from("<2Q", data)
    lists = histories(r, obj)
    model = ZeroForcePost(
        data,
        bytes(r.uc.mem_read(cfg, 0x30)),
        bytes(r.uc.mem_read(r.read(obj + 0x100, "<Q")[0], 0x18)),
        bytes(r.uc.mem_read(pressure + 0x1C, 12)),
        coefficients(r),
        [v for p, v in lists],
        r.read(0x1A2A60, "<d")[0],
        r.read(0x24DDD0, "<d")[0],
        r.read(0x26F978, "<d")[0],
    )
    model.put(0x2F0, output + 6, "Q")
    if r.read(source + 0x1E, "<B")[0] in (0, 1, 2, 5):
        model.distance.put(0x1D8, output + 6, "Q")
    result = model.update(bytes(r.uc.mem_read(source, 0x28)))
    for offset, (nodes, before), values in zip(
        (0x10, 0x28, 0x40), lists, model.histories
    ):
        while len(nodes) < len(values):
            nodes.append(r.alloc(0x18))
        nodes = nodes[: len(values)]
        head = obj + offset
        for index, (pointer, value) in enumerate(zip(nodes, values)):
            r.write(
                pointer,
                "<2QH",
                nodes[index + 1] if index + 1 < len(nodes) else head,
                nodes[index - 1] if index else head,
                value,
            )
        struct.pack_into(
            "<3Q",
            model.data,
            offset,
            nodes[0] if nodes else head,
            nodes[-1] if nodes else head,
            len(nodes),
        )
    for db, offset, value in (
        (cfg + 0x2C, 0x25, model.voltage_update),
        (model.distance.get(8, "Q") + 0x2C, 0x2A, model.distance.average_update),
    ):
        if value is not None:
            index = r.read(db + 0x1B, "<B")[0]
            if index >= 8:
                raise ValueError("Unbounded recent pen index")
            r.write(db + index * 29 + offset, "<Bf", 1, value)
            r.write(db + 0x10, "<I", (r.read(db + 0x10, "<I")[0] + 1) & 0xFFFFFFFF)
    r.uc.mem_write(obj, bytes(model.data))
    r.uc.mem_write(output, bytes(result))


def install_reference_pen_zero_force(r):
    stats = dict(calls=0)

    def replace(uc, address, size, unused):
        args = [uc.reg_read(getattr(arm, "UC_ARM64_REG_X" + str(i))) for i in range(3)]
        run_zero_force(r, *args)
        stats["calls"] += 1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    r.uc.hook_add(UC_HOOK_CODE, replace, begin=0x64C91C, end=0x64C91C)
    return stats

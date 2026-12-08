"""Prediction dispatch using owned inference and private initialized model maps."""

from unicorn import UC_HOOK_CODE, arm64_const as arm
from extract_pen_decision_program import ALL_SUPPORTED, extract_program
from reference_pen_model_presence_hook import find_node
from reference_border_hook import classify_border
from pen_position_combine import combine_position


def run_predict_dispatch(r, programs, obj, source, aux, rows, model, method, history):
    model &= 0xFFFFFFFF
    model = model - 0x100000000 if model >= 0x80000000 else model
    method &= 0xFFFFFFFF
    if method > 9:
        raise ValueError("prediction method outside bounded rows")
    get = lambda p, fmt: r.read(p, fmt)[0]
    states = r.read(aux + 0xE44, "<2I")
    categories = r.read(aux + 0xE4C, "<2I")
    history = (history & 1) or states == (2, 2)
    results = [0xBFF0000000000000] * 2
    row = rows + method * 16
    for axis in range(2):
        vector = obj + 0xB90 + axis * 0xC8
        # Native clears only the low word; upper halves remain meaningful state.
        if axis == 0 or categories[axis] != 1:
            for index in range(25):
                r.write(vector + index * 8, "<I", 0xFFFFFFFF)
        if categories[axis] == 1:
            continue
        if method == 7:
            base = 0xC40 + axis * 0x30
            fields = (base + 8, base, base + 32, base + 40, base + 24, base + 16)
        else:
            base = axis * 0x48
            fields = (
                0x9D0 + base,
                0x9B8 + base,
                0xB70 + axis * 0x70,
                0xB78 + axis * 0x70,
                0xB58 + axis * 0x70,
                0x9E0 + base,
            )
        r.write(vector + 8, "<Q", get(aux + fields[1], "<Q"))
        if states[axis] in (1, 2):
            for index in (0, 2, 3, 4, 5):
                r.write(vector + index * 8, "<Q", get(aux + fields[index], "<Q"))
        if history:
            r.write(vector + 48, "<Q", get(aux + (0xBB8 if axis == 0 else 0xC28), "<Q"))
            r.write(vector + 56, "<Q", get(aux + (0xC28 if axis == 0 else 0xBB8), "<Q"))
        if categories[axis] & 0xFFFFFFFE == 6:
            r.uc.mem_write(
                vector + 64, bytes(r.uc.mem_read(aux + 0xCA0 + axis * 0x88, 17 * 8))
            )
        tree = get(obj + 0x28, "<Q")
        outer = find_node(r, get(tree + 8, "<Q"), model, "<i")
        if not outer:
            raise ValueError("prediction model map is not initialized")
        node = find_node(r, get(outer + 0x30, "<Q"), get(source + 0x2C8, "<B"), "<B")
        if not node:
            raise ValueError("prediction vendor map is not initialized")
        address = get(node + 0x28 + axis * 8, "<Q")
        if address not in programs:
            raise ValueError("prediction entry outside reconstructed programs")
        results[axis] = programs[address].evaluate_bits(r.read(vector, "<25Q"))
        r.write(row + axis * 8, "<Q", results[axis])
        r.write(aux + 0xE20 + axis * 8, "<Q", results[axis])
    import struct

    decoded = struct.unpack("<2d", struct.pack("<2Q", *results))
    flags = r.read(obj + 0xB6E, "<3B")
    near = [(False, None), (False, None)]
    if model == 4:
        for axis in (int(bool(flags[2])), int(not flags[2])):
            antenna = (
                get(aux + 0xE54 + axis, "<B") + get(aux + 0xE60 + axis, "<B") - 4
            ) & 255
            near[axis] = classify_border(r, obj, axis, antenna, 1)
    output, updated = combine_position(
        model,
        decoded,
        r.read(row, "<2d"),
        r.read(aux + 0xDF0, "<2d"),
        r.read(aux + 0xE10, "<2d"),
        get(aux + 0xE6C, "<I"),
        flags[:2],
        flags[2],
        near,
    )
    r.write(row, "<2d", *output)


def install_reference_pen_predict_dispatch(r):
    programs = {address: extract_program(r, address)[0] for address in ALL_SUPPORTED}
    stats = dict(calls=0, model_data="private vendor-derived compiled predictor data")

    def replace(uc, address, size, unused):
        run_predict_dispatch(
            r,
            programs,
            *(uc.reg_read(getattr(arm, "UC_ARM64_REG_X" + str(i))) for i in range(7)),
        )
        stats["calls"] += 1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    r.uc.hook_add(UC_HOOK_CODE, replace, begin=0x67F750, end=0x67F750)
    return stats

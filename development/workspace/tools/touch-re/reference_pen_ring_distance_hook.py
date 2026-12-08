"""Ring-to-tip prediction distance with owned executor and private model data."""

import struct
from unicorn import UC_HOOK_CODE, arm64_const as arm
from extract_pen_decision_program import ALL_SUPPORTED, extract_program
from reference_pen_model_presence_hook import find_node


def run_ring_distance(r, programs, obj, source, aux, x, y):
    get = lambda p, fmt: r.read(p, fmt)[0]
    if (
        get(source + 0x2B0, "<B") not in (1, 2)
        or get(aux + 0xBB8, "<d") == -1
        or r.read(aux + 0xE44, "<2I") != (2, 2)
    ):
        return 0
    if (get(source + 0x2BA, "<B") or get(source + 0x2BB, "<B")) and get(
        aux + 0xE6B, "<B"
    ):
        values = [-get(aux + 0xBB8, "<d"), -get(aux + 0xC28, "<d")]
    else:
        predictions = []
        for axis in range(2):
            vector = obj + 0xB90 + axis * 0xC8
            for index in range(25):
                r.write(vector + index * 8, "<I", 0xFFFFFFFF)
            offsets = [
                v + axis * 0x70
                for v in (0xB58, 0xB60, 0xB70, 0xB78, 0xB90, 0xB98, 0xBA8, 0xBB0)
            ] + [0xC30, 0xC38]
            for index, offset in enumerate(offsets):
                r.write(vector + index * 8, "<Q", get(aux + offset, "<Q"))
            tree = get(obj + 0x28, "<Q")
            outer = find_node(r, get(tree + 8, "<Q"), 1, "<i")
            if not outer:
                raise ValueError("ring distance model map is not initialized")
            node = find_node(
                r, get(outer + 0x30, "<Q"), get(source + 0x2C8, "<B"), "<B"
            )
            if not node:
                raise ValueError("ring distance vendor map is not initialized")
            entry = get(node + 0x28 + axis * 8, "<Q")
            if entry not in programs:
                raise ValueError("ring distance predictor not reconstructed")
            bits = programs[entry].evaluate_bits(r.read(vector, "<25Q"))
            r.write(aux + 0xE30 + axis * 8, "<Q", bits)
            predictions.append(struct.unpack("<d", struct.pack("<Q", bits))[0])
        values = [
            predictions[0] - get(aux + 0xBB8, "<d"),
            predictions[1] - get(aux + 0xC28, "<d"),
        ]
    r.write(x, "<d", values[0])
    r.write(y, "<d", values[1])
    return 1


def install_reference_pen_ring_distance(r):
    programs = {address: extract_program(r, address)[0] for address in ALL_SUPPORTED}
    stats = dict(calls=0, model_data="private vendor-derived compiled predictor data")

    def replace(uc, address, size, unused):
        result = run_ring_distance(
            r,
            programs,
            *(uc.reg_read(getattr(arm, "UC_ARM64_REG_X" + str(i))) for i in range(5)),
        )
        uc.reg_write(arm.UC_ARM64_REG_X0, result)
        stats["calls"] += 1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    r.uc.hook_add(UC_HOOK_CODE, replace, begin=0x67FEE8, end=0x67FEE8)
    return stats

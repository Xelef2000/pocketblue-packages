"""Initialized-map availability for both near-border predictor directions."""

from unicorn import UC_HOOK_CODE, arm64_const as arm
from reference_pen_model_presence_hook import find_node


def run_near_model_presence(r, obj, source):
    get = lambda p, fmt: r.read(p, fmt)[0]
    if not get(get(0xC2E3B8, "<Q"), "<B"):
        return 0
    tree = get(obj + 0x28, "<Q")
    for key in (2, 3):
        outer = find_node(r, get(tree + 8, "<Q"), key, "<i")
        if not outer or not find_node(
            r, get(outer + 0x30, "<Q"), get(source + 0x2C8, "<B"), "<B"
        ):
            return 0
    return 1


def install_reference_pen_near_model_presence(r):
    stats = dict(calls=0)

    def replace(uc, address, size, unused):
        result = run_near_model_presence(
            r, uc.reg_read(arm.UC_ARM64_REG_X0), uc.reg_read(arm.UC_ARM64_REG_X1)
        )
        uc.reg_write(arm.UC_ARM64_REG_X0, result)
        stats["calls"] += 1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    r.uc.hook_add(UC_HOOK_CODE, replace, begin=0x66C404, end=0x66C404)
    return stats

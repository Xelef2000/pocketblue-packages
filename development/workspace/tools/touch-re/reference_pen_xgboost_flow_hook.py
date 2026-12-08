"""Whole position prediction orchestration using reconstructed scalar flows."""

from unicorn import UC_HOOK_CODE, arm64_const as arm
from extract_pen_decision_program import ALL_SUPPORTED, extract_program
from pen_ring_history import RingHistory
from pen_model_area import model_area, near_edge_model
from reference_pen_feature_flow_hook import run_feature_flow
from reference_pen_predict_dispatch_hook import run_predict_dispatch


def run_xgboost_flow(r, programs, scratch, obj, source, aux, rows, near, border):
    get = lambda p, fmt: r.read(p, fmt)[0]
    if get(source + 0x2B0, "<B") not in (1, 2):
        return
    near, border = bool(near & 1), bool(border & 1)
    for axis in range(2):
        if get(aux + 0xE4C + axis * 4, "<I") == 10:
            r.write(aux + 0xE4C + axis * 4, "<I", 3)
    count = get(obj + 0x240, "<I")
    if not 1 <= count <= 32:
        raise ValueError("Xgboost region count outside bounded table")
    table = get(obj + 0x248, "<Q")
    regions = [r.read(table + i * 8 + 4, "<4B") for i in range(count)]
    stitched = get(obj + 0x254, "<I")
    lookup = ()
    if stitched == 1 and count > 1:
        length = get(get(0xC2E258, "<Q") + 2, "<H")
        if length > 256:
            raise ValueError("Xgboost region lookup is unbounded")
        lookup = bytes(r.uc.mem_read(get(get(0xC2E970, "<Q") + 8, "<Q"), length))
    current = tuple(
        (get(aux + 0xE54 + a, "<B") + get(aux + 0xE60 + a, "<B") - 4) & 255
        for a in range(2)
    )
    reference = r.read(aux + 0xE64, "<2B")
    area = model_area(current, reference, regions, stitched, lookup)
    r.write(aux + 0xE70, "<I", area)
    state = RingHistory(*r.read(aux + 0x600, "<2d2IB"))
    distance = (0.0, 0.0)
    if not get(obj + 0xD2F, "<B"):
        state.missing_signal()
        available = (area == 1 and near) or (area == 2 and border)
        if not state.during_corruption():
            if state.valid_history():
                state.start()
            elif not available:
                state.force = 1
        elif available:
            state.force = 0
    else:
        tip, ring = r.read(aux + 0xDF0, "<2d"), r.read(aux + 0xE00, "<2d")
        distance = tuple(a - b for a, b in zip(tip, ring))
        state.set_history(*distance)
    history = False
    if state.use_history():
        old = state.get_history()
        if area == 0 or (area == 1 and not near) or (area == 2 and not border):
            distance = old
            history = True
    r.write(
        aux + 0x600,
        "<2d2IB",
        state.x,
        state.y,
        state.remaining,
        state.recovery,
        state.force,
    )
    r.write(scratch, "<2d", *distance)
    run_feature_flow(r, obj, source, aux, scratch, area, near, border, history)
    categories = r.read(aux + 0xE4C, "<2I")
    methods = r.read(aux + 0xE44, "<2I")
    if methods[0] == 5 or categories[0] & 0xFFFFFFFE == 4 or categories[1] == 4:
        return
    if (not state.during_corruption() and 1 in methods) or state.force_centroids():
        r.write(aux + 0xE44, "<4I", 1, 1, 1, 1)
        return
    if 6 in categories:
        model, border_index = near_edge_model(
            current,
            reference,
            regions,
            stitched,
            lookup,
            r.read(obj + 0xB6E, "<2B"),
            get(obj + 0xB70, "<B"),
        )
        r.write(aux + 0xE6C, "<I", border_index)
        run_predict_dispatch(r, programs, obj, source, aux, rows, 0, 3, history)
        run_predict_dispatch(r, programs, obj, source, aux, rows, 4, 7, history)
        method = 6
    elif 7 in categories:
        model, method = 4, 7
    else:
        model, method = 0, 3
    run_predict_dispatch(r, programs, obj, source, aux, rows, model, method, history)
    if any(v > 9 for v in categories):
        raise ValueError("Xgboost category outside position rows")
    x = get(rows + categories[0] * 16, "<Q")
    y = get(rows + categories[1] * 16 + 8, "<Q")
    r.write(aux + 0xDC0, "<4Q", x, y, x, y)


def install_reference_pen_xgboost_flow(r):
    programs = {a: extract_program(r, a)[0] for a in ALL_SUPPORTED}
    scratch = r.alloc(16)
    stats = dict(calls=0, model_data="private vendor-derived compiled predictor data")

    def replace(uc, address, size, unused):
        run_xgboost_flow(
            r,
            programs,
            scratch,
            *(uc.reg_read(getattr(arm, "UC_ARM64_REG_X" + str(i))) for i in range(6)),
        )
        stats["calls"] += 1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    r.uc.hook_add(UC_HOOK_CODE, replace, begin=0x66F72C, end=0x66F72C)
    return stats

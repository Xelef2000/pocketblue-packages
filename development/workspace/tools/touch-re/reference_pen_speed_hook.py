"""Private scalar/container adapter for the owned speed estimator."""

import struct
from unicorn import UC_HOOK_CODE, arm64_const as arm
from pen_speed import SpeedEstimator

PROFILE = {
    "noise_a": "27mNoiseLinearFunctionFactorAE",
    "noise_b": "27mNoiseLinearFunctionFactorBE",
    "min_time": "40mMinTimeDeltaForRoughEstimatorInMillisecE",
    "max_time": "40mMaxTimeDeltaForRoughEstimatorInMillisecE",
    "position_noise": "25mPositionToNoiseThresholdE",
    "min_position_noise": "33mMinValidPositionToNoiseThresholdE",
    "hysteresis": "32mFilterEstimatorHysteresisFactorE",
    "max_speed": "45mMaxSpeedBeforeQuantizationHimetricToMillisecE",
    "inverse_max": "33mInvertMaxSpeedBeforeQuantizationE",
    "data_count": "23mDataPointsHistoryCountE",
    "speed_count": "18mSpeedHistoryCountE",
}


def load_speed(r, obj):
    profile = {
        name: r.read(
            r.symbol("_ZN25PenSpeedEstimationManager" + symbol),
            "<Q" if name.endswith("_count") else "<f",
        )[0]
        for name, symbol in PROFILE.items()
    }
    if max(profile["data_count"], profile["speed_count"]) > 4096:
        raise ValueError("Unbounded speed profile")
    weight_pointer = r.read(
        r.symbol("_ZN25PenSpeedEstimationManager20mSpeedHistoryWeightsE"), "<Q"
    )[0]
    profile["weights"] = (
        r.read(weight_pointer, "<" + str(profile["speed_count"]) + "f")
        if profile["speed_count"]
        else ()
    )

    def linked(offset, fmt):
        pointers, values = [], []
        head = obj + offset
        pointer = r.read(head, "<Q")[0]
        count = r.read(head + 16, "<Q")[0]
        while pointer != head:
            if pointer in pointers or len(pointers) >= 4096:
                raise ValueError("Invalid speed history list")
            pointers.append(pointer)
            value = r.read(pointer + 16, fmt)
            values.append(value if len(value) > 1 else value[0])
            pointer = r.read(pointer, "<Q")[0]
        if len(values) != count:
            raise ValueError("Speed history count mismatch")
        return pointers, values

    history_ptrs, history = linked(8, "<2i2fi")
    speed_ptrs, speeds = linked(0x20, "<f")

    def vector(offset, fmt):
        start, end, capacity = r.read(obj + offset, "<3Q")
        stride = struct.calcsize(fmt)
        if not start <= end <= capacity or (end - start) % stride:
            raise ValueError("Invalid speed vector")
        return [r.read(ptr, fmt) for ptr in range(start, end, stride)]

    state = SpeedEstimator(
        bytes(r.uc.mem_read(obj, 0x98)),
        history,
        speeds,
        [n[0] for n in vector(0x40, "<f")],
        vector(0x58, "<4f"),
        profile,
    )
    return state, history_ptrs, speed_ptrs


def store_speed(r, obj, state, history_ptrs, speed_ptrs):
    # Container addresses are adapter storage, not estimator inputs.
    for begin, end in ((0x38, 0x40), (0x70, 0x98)):
        r.uc.mem_write(obj + begin, bytes(state.data[begin:end]))

    def linked(offset, pointers, values, fmt, allocation):
        while len(pointers) < len(values):
            pointers.append(r.alloc(allocation))
        pointers = pointers[: len(values)]
        head = obj + offset
        for i, (pointer, value) in enumerate(zip(pointers, values)):
            r.write(
                pointer,
                "<2Q",
                pointers[i + 1] if i + 1 < len(pointers) else head,
                pointers[i - 1] if i else head,
            )
            r.write(
                pointer + 16, fmt, *(value if isinstance(value, tuple) else (value,))
            )
        r.write(
            head,
            "<3Q",
            pointers[0] if pointers else head,
            pointers[-1] if pointers else head,
            len(pointers),
        )

    linked(8, history_ptrs, state.history, "<2i2fi", 0x28)
    linked(0x20, speed_ptrs, state.speeds, "<f", 0x18)

    def vector(offset, values, fmt):
        start, end, capacity = r.read(obj + offset, "<3Q")
        stride = struct.calcsize(fmt)
        if len(values) * stride > capacity - start:
            start = r.alloc(max(len(values), 32) * stride)
            capacity = start + max(len(values), 32) * stride
        for i, value in enumerate(values):
            r.write(
                start + i * stride,
                fmt,
                *(value if isinstance(value, tuple) else (value,)),
            )
        r.write(obj + offset, "<3Q", start, start + len(values) * stride, capacity)

    vector(0x40, state.times, "<f")
    vector(0x58, state.features, "<4f")


def run_speed(r, obj, source, output):
    state, history, speeds = load_speed(r, obj)
    result = state.update(bytes(r.uc.mem_read(source, 0xC0)))
    store_speed(r, obj, state, history, speeds)
    r.uc.mem_write(output, result)


def install_reference_pen_speed(r):
    stats = dict(calls=0)

    def replace(uc, address, size, unused):
        args = [uc.reg_read(getattr(arm, "UC_ARM64_REG_X" + str(i))) for i in range(3)]
        run_speed(r, *args)
        stats["calls"] += 1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    r.uc.hook_add(UC_HOOK_CODE, replace, begin=0x65F0F4, end=0x65F0F4)
    return stats

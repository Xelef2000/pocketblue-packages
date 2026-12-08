"""Voltage regression and proximity network, retaining private calibration data."""

import math, struct
from unicorn import UC_HOOK_CODE, arm64_const as arm
from pen_pressure import f32
from pen_analog_zero_features import moments, features, quadratic, divide


def sigmoid(value):
    argument = f32(value * -2.0)
    if argument > 88.72283:
        exponential = float("inf")
    else:
        exponential = f32(math.exp(argument))
    return f32(divide(2.0, f32(exponential + 1.0)) - 1.0)


def dot(values, weights, bias=0.0):
    for a, b in zip(values, weights):
        bias = f32(bias + f32(a * b))
    return bias


def proximity(r, values, cfg):
    lower = r.read(cfg + 0x78, "<f")[0]
    offsets = r.read(cfg + 4, "<14f")
    gains = r.read(cfg + 0x40, "<14f")
    mapped = [
        f32(lower + f32(f32(v - o) * g)) for v, o, g in zip(values, offsets, gains)
    ]
    first = [
        sigmoid(
            dot(
                mapped,
                r.read(cfg + 0xF4 + i * 56, "<14f"),
                r.read(cfg + 0x80 + i * 4, "<f")[0],
            )
        )
        for i in range(28)
    ]
    second = [
        sigmoid(
            dot(
                first,
                r.read(cfg + 0x76C + i * 112, "<28f"),
                r.read(cfg + 0x718 + i * 4, "<f")[0],
            )
        )
        for i in range(20)
    ]
    result = dot(second, r.read(cfg + 0x1038, "<20f"), r.read(cfg + 0x1030, "<f")[0])
    offset, gain, lower = (
        r.read(cfg + 0x108C, "<f")[0],
        r.read(cfg + 0x1094, "<f")[0],
        r.read(cfg + 0x1098, "<f")[0],
    )
    return f32(offset + divide(f32(result - lower), gain))


def voltage(r, signals, offsets, cfg):
    values = [
        f32(math.sqrt(x)) if x >= 0 else float("nan") for x in r.read(signals, "<36f")
    ]
    vector = features(moments(values, [0.0] * 20), r.read(offsets, "<2i"))
    return dot(quadratic(vector), r.read(cfg, "<182f"))


def ring_corruption(r, values, cycle, valid):
    last = r.read(0xC2E978, "<Q")[0]
    history = r.read(0xC2E980, "<Q")[0]
    if valid & 1:
        r.write(last, "<I", cycle & 0xFFFFFFFF)
        r.write(history, "<4f", *values[10:14])
        return True
    if ((cycle - r.read(last, "<I")[0]) & 0xFFFFFFFF) >= 10:
        return False
    values[10:14] = r.read(history, "<4f")
    return True


def distance(r, signals, offsets, cfg, voltage_value, valid, cycle, out):
    scale = f32(voltage_value * voltage_value)
    values = [divide(x, scale) for x in r.read(signals, "<36f")]
    m = moments(values, [0.0] * 20)
    if r.read(cfg, "<f")[0] <= f32(m[0] + m[5]):
        vector = features(m, r.read(offsets, "<2i"))
        if not ring_corruption(r, vector, cycle, valid):
            return 0
        result = proximity(r, vector, cfg + 8)
    else:
        result = r.read(cfg + 4, "<f")[0]
    r.write(out, "<f", result)
    return 1


def install_reference_pen_analog_zero_calculators(r):
    stats = dict(
        calls=0, libm="host exp rounded to binary32, matching replay oracle convention"
    )

    def replace(uc, address, size, unused):
        args = [uc.reg_read(getattr(arm, "UC_ARM64_REG_X" + str(i))) for i in range(6)]
        if address == 0x6947EC:
            value = voltage(r, *args[1:4])
        elif address == 0x6938D0:
            value = proximity(r, r.read(args[0], "<14f"), args[1])
        elif address == 0x6949E8:
            value = struct.unpack(
                "<f", uc.reg_read(arm.UC_ARM64_REG_S0).to_bytes(4, "little")
            )[0]
            uc.reg_write(arm.UC_ARM64_REG_X0, distance(r, *args[:3], value, *args[3:6]))
            value = None
        else:
            raise ValueError("unknown zero-force calculator entry")
        if value is not None:
            uc.reg_write(
                arm.UC_ARM64_REG_S0, int.from_bytes(struct.pack("<f", value), "little")
            )
        stats["calls"] += 1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    for address in (0x6947EC, 0x6938D0, 0x6949E8):
        r.uc.hook_add(UC_HOOK_CODE, replace, begin=address, end=address)
    return stats

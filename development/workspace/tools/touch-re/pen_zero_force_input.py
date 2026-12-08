"""Prepare zero-force postprocessing inputs from decoded pen processing output."""


def prepare_zero_force(source, pressure_enabled):
    result = bytearray(0x28)
    result[:24] = source[0x134:0x14C]
    if pressure_enabled:
        result[0x18:0x1C] = source[0xD8:0xDC]
        result[0x1C:0x1E] = source[0x74:0x76]
    result[0x1E] = source[0xB0]
    result[0x20:0x22] = source[0xA0:0xA2]
    result[0x24:0x28] = source[0x18:0x1C]
    return result

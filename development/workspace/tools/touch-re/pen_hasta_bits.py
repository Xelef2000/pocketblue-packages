"""Bounded Hasta bit parsing and integrity checks."""

import math
import struct


def reset_aggregation(data):
    data[0xB0] = 0
    data[0xA7:0xA9] = bytes(2)
    data[0xAC:0xB0] = bytes(4)
    data[0x28:0x4C] = bytes(0x24)


def increment(data, offset):
    value = struct.unpack_from("<I", data, offset)[0]
    struct.pack_into("<I", data, offset, (value + 1) & 0xFFFFFFFF)


def parse_bits(data, thresholds):
    data[0x9C:0xA7] = bytes(11)
    data[0xB3:0xB5] = bytes(2)
    low_index, high_index = 1, 0
    for index in range(16):
        bit = data[0x4C + index]
        power = struct.unpack_from("<i", data, 0x5C + index * 4)[0]
        magnitude = -power if power < 0 else power
        if magnitude == 0x80000000:
            magnitude = -0x80000000
        weak = magnitude < int(math.sqrt(thresholds[0 if bit else 1]))
        if weak:
            data[0xB3] += 1
            if index > 7:
                data[0xB4] += 1
        if index < 11:
            if index > 3 and index != 8:
                data[0xA2 - low_index] = bit
                low_index += 1
        elif not weak or index > 7:
            data[0xA2 + high_index] = bit
            high_index += 1
    return data[0xA2] | data[0xA3] << 1 | data[0xA4] << 2


def hamming(data, permutation):
    bits = bytearray(16)
    delta = 1
    for index in range(16):
        if index < 5 - delta:
            target = permutation[index]
        elif index == 8:
            delta = 0
            target = 7
        else:
            target = permutation[index + delta]
        bits[target] = data[0x4C + index]
    parity = [1] * 5
    for index in range(15):
        for row, mask in enumerate((0x5555, 0x6666, 0x7878)):
            if mask >> index & 1:
                parity[row] ^= bits[index]
        if 7 <= index < 15:
            parity[3] ^= bits[index]
        parity[4] ^= bits[index]
    parity[4] ^= bits[15]
    check = (parity[3] ^ 1) if not any(parity[:3]) else 0
    valid = (parity[4] == 0 or check != 0) and (check != 0 or parity[4] != 0)
    data[0x4C:0x5C] = bytes(16)
    if valid:
        increment(data, 0xC)
    else:
        reset_aggregation(data)
        increment(data, 4)
    return bool(valid), parity[3]


def crc4(bits):
    if len(bits) != 36 or any(b not in (0, 1) for b in bits):
        raise ValueError("CRC requires 36 Boolean bits")
    # Shift-register recurrence equivalent to the native unrolled XOR chain.
    state = [bits[4], bits[5], bits[6], bits[7] ^ bits[4]]
    for bit in bits[8:]:
        next_bit = state[1] ^ state[0] ^ bit
        state = [state[1], state[2], state[3], next_bit]
    check = [state[1] ^ state[0], state[2] ^ state[1], state[3] ^ state[2], state[3]]
    return list(bits[:4]) == check


def convert_bits(bits, start, end):
    if (
        not 0 <= start <= 255
        or not 0 <= end <= 255
        or end >= len(bits)
        or end - start >= 8
    ):
        raise ValueError("Invalid bounded bit span")
    result = 0
    for index in range(start, end + 1):
        if bits[index]:
            result |= 1 << ((end - index) & 31)
    return result & 255

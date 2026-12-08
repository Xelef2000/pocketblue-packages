"""Antenna coordinates to stitched sensor coordinates."""

import math


def trunc_i32(value):
    if math.isnan(value):
        return 0
    return int(max(-(2**31), min(2**31 - 1, value)))


def convert_ant(
    value, scale, count, enabled, bypass, peak, width, gap, starts, edges, seam, flag
):
    initial = trunc_i32(scale * value + 0.5)
    if count < 2 or enabled or bypass & 1:
        return initial, flag
    if count > 3:
        raise ValueError("bounded sensor topology supports at most three regions")
    peak = ((peak + 128) & 255) - 128
    selected = count - 1
    found = False

    def position(region):
        offset = ((width + gap) * (region & 255)) & 0xFFFFFFFF
        return trunc_i32((value - starts[region]) * scale + float(offset) + 0.5)

    for index in range(count - 1):
        if selected < 2 and peak <= edges[index]:
            found = True
            selected = index
        candidate = position(selected)
        if seam[0] <= candidate <= seam[1]:
            flag = 1
            midpoint = seam[0] + (seam[1] - seam[0]) // 2
            selected = index + int(midpoint < candidate)
        elif found:
            break
    return position(selected), flag

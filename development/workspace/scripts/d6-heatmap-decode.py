#!/usr/bin/env python3
"""Parse Microsoft D6 mode-2 heat frames and estimate finger centroids."""

import argparse
from collections import deque
from pathlib import Path
from statistics import median


PANEL_NAMES = {0x0A: "right", 0x3C: "left"}
OUTER_LENGTH = 776
HEAT_OFFSET = 10
HEAT_LENGTH = 646
MATRIX_OFFSET = 26
MATRIX_LENGTH = 630
AUX_OFFSET = 656


def parse_frame(data):
    if len(data) < AUX_OFFSET + 25:
        raise ValueError(f"short frame: {len(data)} bytes")
    report_id = data[0]
    if report_id not in PANEL_NAMES:
        raise ValueError(f"not a D6 heat report: 0x{report_id:02x}")

    scan_time = int.from_bytes(data[1:3], "little")
    outer_length = int.from_bytes(data[3:5], "little")
    heat_length = int.from_bytes(data[HEAT_OFFSET : HEAT_OFFSET + 2], "little")
    matrix_length = int.from_bytes(data[22:24], "little")
    width = data[AUX_OFFSET + 23]
    height = data[AUX_OFFSET + 24]

    if outer_length != OUTER_LENGTH:
        raise ValueError(f"unexpected outer length: {outer_length}")
    if heat_length != HEAT_LENGTH:
        raise ValueError(f"unexpected heat-record length: {heat_length}")
    if matrix_length != MATRIX_LENGTH:
        raise ValueError(f"unexpected matrix length: {matrix_length}")
    if width * height != matrix_length:
        raise ValueError(
            f"invalid dimensions: {width}x{height} != {matrix_length} samples"
        )

    matrix = data[MATRIX_OFFSET : MATRIX_OFFSET + matrix_length]
    return PANEL_NAMES[report_id], scan_time, width, height, matrix


def contacts(matrix, width, height, threshold, minimum_weight):
    baseline = int(median(matrix))
    strength = [max(0, baseline - value) for value in matrix]
    active = {index for index, value in enumerate(strength) if value >= threshold}
    found = []

    while active:
        seed = active.pop()
        queue = deque([seed])
        component = [seed]
        while queue:
            index = queue.popleft()
            x, y = divmod(index, height)
            for nx in range(max(0, x - 1), min(width, x + 2)):
                for ny in range(max(0, y - 1), min(height, y + 2)):
                    neighbor = nx * height + ny
                    if neighbor in active:
                        active.remove(neighbor)
                        queue.append(neighbor)
                        component.append(neighbor)

        weight = sum(strength[index] for index in component)
        if weight < minimum_weight:
            continue
        x = sum((index // height) * strength[index] for index in component) / weight
        y = sum((index % height) * strength[index] for index in component) / weight
        peak = max(strength[index] for index in component)
        found.append((weight, x, y, peak, len(component)))

    found.sort(reverse=True)
    return baseline, found


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("frames", type=Path, nargs="+")
    parser.add_argument("--threshold", type=int, default=8)
    parser.add_argument("--minimum-weight", type=int, default=40)
    args = parser.parse_args()

    for path in args.frames:
        panel, scan_time, width, height, matrix = parse_frame(path.read_bytes())
        baseline, detected = contacts(
            matrix, width, height, args.threshold, args.minimum_weight
        )
        summary = []
        for _, x, y, peak, cells in detected:
            summary.append(
                f"grid=({x:.2f},{y:.2f}) "
                f"norm=({x / (width - 1):.3f},{y / (height - 1):.3f}) "
                f"peak={peak} cells={cells}"
            )
        print(
            f"{path.name}: panel={panel} scan=0x{scan_time:04x} "
            f"matrix={width}x{height} baseline={baseline} "
            f"contacts={len(detected)}"
            + (" " + "; ".join(summary) if summary else "")
        )


if __name__ == "__main__":
    main()

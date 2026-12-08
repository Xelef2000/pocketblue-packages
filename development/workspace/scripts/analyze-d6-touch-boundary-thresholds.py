#!/usr/bin/env python3
"""Compare boundary centroid thresholds on isolated recorded contacts.

Diagnostic only: whole-frame centroids are not the full IPTSD cluster/tracker.
No fitting to targets and no live settings changes. Reports per-contact median
positions, preserving repeat observations instead of averaging target errors.
"""
import argparse
import importlib.util
import json
from pathlib import Path

import numpy as np

spec = importlib.util.spec_from_file_location(
    "edge_capture", Path(__file__).with_name("analyze-d6-edge-capture.py"))
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw")
    parser.add_argument("browser")
    args = parser.parse_args()
    frames = module.read_frames(args.raw)
    with open(args.browser) as stream:
        capture = json.load(stream)
    geometry = capture["geometry"]
    print("contact panel target_local_x frames centroid_x_at_threshold_0_3_6_12")
    for contact in capture["rows"]:
        target = contact["target"]
        panel = target["panel"]
        start = geometry["timeOrigin"] + contact["samples"][0][0]
        end = geometry["timeOrigin"] + contact["samples"][-1][0]
        candidates = [m.astype(float) for t, rid, m in frames
                      if rid == (0x3c, 0x0a)[panel] and start <= t <= end]
        estimates = []
        for matrix in candidates:
            signal = np.maximum(np.median(matrix) - matrix, 0)
            if signal.max() < 16:
                continue
            positions = []
            for threshold in (0, 3, 6, 12):
                weights = np.maximum(signal - threshold, 0).sum(axis=1)
                positions.append(float(np.dot(np.arange(21), weights) /
                                       weights.sum()) if weights.sum() else np.nan)
            estimates.append(positions)
        local_x = target["x"] * 2 - panel
        values = np.nanmedian(estimates, axis=0).round(4).tolist() if estimates else None
        print(contact["index"] + 1, panel, round(local_x, 3), len(estimates), values)


if __name__ == "__main__":
    main()

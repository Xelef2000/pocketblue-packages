#!/usr/bin/env python3
"""Inspect information surviving in isolated edge heatmaps, without fitting targets.

Reports raw signal strength and inward-tail ratios. Whole-frame diagnostic,
not a contact estimator; intended only for saved single-finger captures.
"""
import argparse
import importlib.util
import json
from pathlib import Path

import numpy as np

spec = importlib.util.spec_from_file_location(
    'capture', Path(__file__).with_name('analyze-d6-edge-capture.py'))
capture_module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(capture_module)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('raw')
    parser.add_argument('browser')
    args = parser.parse_args()
    frames = capture_module.read_frames(args.raw)
    with open(args.browser) as stream:
        browser = json.load(stream)
    origin = browser['geometry']['timeOrigin']
    print('contact panel targetX targetY frames peak median_tail_ratios_1_2_3 tail1_p10_p90 duplicate_fraction')
    for row in browser['rows']:
        if row['end'] != 'pointerup' or row['multitouch']:
            continue
        target = row['target']
        panel = target['panel']
        local_x = target['x'] * 2 - panel
        if .15 < local_x < .85:
            continue
        start = origin + row['samples'][0][0]
        end = origin + row['samples'][-1][0]
        # Settled window for holds, whole contact for short taps.
        if end - start > 900:
            end = start + 900
            start += 300
        values = []
        for time, report_id, raw in frames:
            if report_id != (0x3c, 0x0a)[panel] or not start <= time <= end:
                continue
            signal = np.maximum(np.median(raw) - raw.astype(float), 0)
            if signal.max() < 16:
                continue
            if local_x > .5:
                signal = signal[::-1]
            # Rows0/1 are duplicate edge samples. Ratios measure inward tail,
            # not a guessed physical coordinate or duplicated-edge centroid.
            marginal = signal.sum(axis=1)
            if marginal[1] <= 0:
                continue
            ratios = marginal[2:5] / marginal[1]
            values.append([signal.max(), *ratios,
                           float(np.array_equal(signal[0], signal[1]))])
        if not values:
            continue
        values = np.array(values)
        print(row['index']+1, panel, round(local_x, 3), round(target['y'], 3),
              len(values), round(float(np.median(values[:, 0])), 2),
              np.median(values[:, 1:4], axis=0).round(4).tolist(),
              np.percentile(values[:, 1], [10, 90]).round(4).tolist(),
              round(float(values[:, 4].mean()), 3))


if __name__ == '__main__':
    main()

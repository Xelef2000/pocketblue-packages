#!/usr/bin/env python3
"""Offline raw/browser comparison; exploratory fits do not modify calibration.

Requires numpy/scipy. Fits 1-D signal marginals, omitting duplicate border
samples. This is not an implementation of IPTSD's full detector or tracking.
"""
import argparse
import json
import struct
from collections import Counter

import numpy as np
from scipy.optimize import least_squares


def read_frames(path):
    frames = []
    with open(path, 'rb') as stream:
        while header := stream.read(10):
            if len(header) != 10:
                raise ValueError('Incomplete capture header')
            ns, length = struct.unpack('<QH', header)
            report = stream.read(length)
            if len(report) != length:
                raise ValueError('Incomplete capture report')
            if len(report) < 681 or report[0] not in (0x0a, 0x3c):
                raise ValueError('Invalid heatmap report')
            if tuple(report[679:681]) != (21, 30):
                raise ValueError('Unexpected geometry')
            matrix = np.frombuffer(report[26:656], dtype=np.uint8).reshape(21, 30)
            frames.append((ns / 1e6, report[0], matrix))
    return frames


def fit_axis(profile):
    # Omit the duplicated outermost samples, but retain their original index.
    x = np.arange(1, len(profile) - 1, dtype=float)
    y = profile[1:-1]
    peak = float(y.max())
    if peak <= 0:
        return None
    initial = [peak, float(x[y.argmax()]), 0.7]
    def residual(p):
        amplitude, center, sigma = p
        return amplitude * np.exp(-0.5 * ((x-center)/sigma)**2) - y
    result = least_squares(residual, initial,
        bounds=([0, -0.5, 0.25], [peak*20, len(profile)-0.5, 2.5]))
    return result.x[1], result.x[2], np.sqrt(np.mean(result.fun**2))/peak


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('raw')
    parser.add_argument('browser')
    args = parser.parse_args()
    frames = read_frames(args.raw)
    with open(args.browser, encoding='utf-8') as stream:
        capture = json.load(stream)
    counts = Counter()
    for _, _, m in frames:
        counts.update({
            'left': int(np.array_equal(m[0], m[1])),
            'right': int(np.array_equal(m[-1], m[-2])),
            'top': int(np.array_equal(m[:, 0], m[:, 1])),
            'bottom': int(np.array_equal(m[:, -1], m[:, -2])),
        })
    print(f'{len(frames)} frames; identical border pairs: {dict(counts)}')
    print('index panel frames browser_down_error_px exploratory_raw_centroid exploratory_fit_xy_sigma')
    geometry = capture['geometry']
    for contact in capture['rows']:
        target = contact['target']
        start = geometry['timeOrigin'] + contact['samples'][0][0]
        end = geometry['timeOrigin'] + contact['samples'][-1][0]
        report_id = (0x3c, 0x0a)[target['panel']]
        candidates = [m for t, rid, m in frames if rid == report_id and start-30 <= t <= end]
        if not candidates:
            print(contact['index']+1, 'NO MATCHED RAW FRAME')
            continue
        m = min(candidates, key=lambda m: int(m.sum())).astype(float)
        signal = np.maximum(np.median(m)-m, 0)
        centroid_signal = np.maximum(signal-12, 0)
        profiles = (signal.sum(axis=1), signal.sum(axis=0))
        centroids = [float(np.dot(np.arange(n), centroid_signal.sum(axis=axis))/centroid_signal.sum())
                     for n, axis in ((21, 1), (30, 0))]
        fits = [fit_axis(p) for p in profiles]
        sample = contact['samples'][0]
        error = (sample[1]-target['x']*geometry['width'], sample[2]-target['y']*geometry['height'])
        print(contact['index']+1, target['panel'], len(candidates),
              tuple(round(x, 2) for x in error),
              tuple(round(x, 3) for x in centroids),
              [tuple(round(float(x), 3) for x in f) if f else None for f in fits])


if __name__ == '__main__':
    main()

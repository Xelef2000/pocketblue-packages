#!/usr/bin/env python3
"""Offline identifiability test, not a driver or complete detector replay.

Fit Gaussian center/amplitude with fixed widths, omitting duplicate borders.
Targets are used only for scoring. Reject extrapolations sensitive to width.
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


def fit(profile, sigma):
    n = len(profile)
    x = np.arange(1, n-1)
    y = profile[1:-1]
    if y.max() <= 0:
        return np.nan
    centers = np.linspace(-.5, n-.5, 401)
    model = np.exp(-.5*((x[None, :] - centers[:, None])/sigma)**2)
    amplitudes = (model@y)/(model*model).sum(axis=1)
    residual = ((model*amplitudes[:, None]-y)**2).sum(axis=1)
    return centers[residual.argmin()]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('raw')
    parser.add_argument('browser')
    args = parser.parse_args()
    frames = capture_module.read_frames(args.raw)
    with open(args.browser) as stream:
        data = json.load(stream)
    g = data['geometry']
    print('contact panel axis target errors_px_sigma_.6_.8_1.0 width_sensitivity_px')
    for row in data['rows']:
        target = row['target']
        start = g['timeOrigin']+row['samples'][0][0]
        end = g['timeOrigin']+row['samples'][-1][0]
        matrices = [m for t, rid, m in frames
                    if rid == (0x3c, 0x0a)[target['panel']] and start <= t <= end]
        # Fixed-width shape choices deliberately not fitted to target locations.
        for axis, (position, scale, n) in enumerate((
                (target['x']*2-target['panel'], g['width']/2, 21),
                (target['y'], g['height'], 30))):
            if .12 < position < .88:
                continue
            estimates = []
            for matrix in matrices:
                signal = np.maximum(np.median(matrix)-matrix.astype(float), 0)
                if signal.max() < 16:
                    continue
                profile = signal.sum(axis=1-axis)
                estimates.append([fit(profile, s)/(n-1) for s in (.6,.8,1.0)])
            if not estimates:
                continue
            medians = np.median(estimates,axis=0)
            errors = (medians-position)*scale
            print(row['index']+1,target['panel'],'xy'[axis],round(position,3),
                  np.round(errors,2).tolist(),round(float(np.ptp(medians)*scale),2))


if __name__ == '__main__':
    main()

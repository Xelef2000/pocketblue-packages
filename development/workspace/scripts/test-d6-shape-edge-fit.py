#!/usr/bin/env python3
"""Offline edge-fit feasibility test, not an IPTSD implementation.

Fit visible orthogonal width, assume approximately round physical contact,
then infer the clipped-axis center. Vary aspect ratio +/-25% to expose
non-identifiability. Targets never enter estimation or confidence decisions.
No calibration training; evaluate separate recorded sessions unchanged.
"""
import argparse
import importlib.util
import json
from pathlib import Path

import numpy as np
from scipy.optimize import least_squares

spec = importlib.util.spec_from_file_location(
    'capture', Path(__file__).with_name('analyze-d6-edge-capture.py'))
capture = importlib.util.module_from_spec(spec)
spec.loader.exec_module(capture)


def fixed_width_fit(profile, sigma):
    x = np.arange(1, len(profile)-1, dtype=float)
    y = profile[1:-1]
    centers = np.linspace(-.5, len(profile)-.5, 801)
    models = np.exp(-.5*((x[None, :]-centers[:, None])/sigma)**2)
    amplitudes = (models@y)/np.maximum((models*models).sum(axis=1), 1e-30)
    residuals = ((models*amplitudes[:, None]-y)**2).sum(axis=1)
    best = int(residuals.argmin())
    error = np.sqrt(residuals[best]/max(float(y@y), 1e-30))
    return centers[best], error, best in (0, len(centers)-1)


def estimate(signal):
    # Exclude duplicated border rows/columns in BOTH marginals.
    profiles = (signal[:, 1:-1].sum(axis=1), signal[1:-1, :].sum(axis=0))
    result = []
    for axis in (0, 1):
        profile = profiles[axis]
        peak = 1 + int(profile[1:-1].argmax())
        if 3 < peak < len(profile)-4:
            continue
        other = profiles[1-axis]
        other_peak = 1 + int(other[1:-1].argmax())
        # A corner has no visible untruncated width: abstain, don't invent one.
        if not 3 < other_peak < len(other)-4:
            result.append((axis, None, 'orthogonal-edge'))
            continue
        x = np.arange(1, len(other)-1, dtype=float)
        y = other[1:-1]
        amplitude = float(y.max())
        fitted = least_squares(
            lambda p: p[0]*np.exp(-.5*((x-p[1])/p[2])**2)-y,
            [amplitude, other_peak, .8],
            bounds=([0, 1, .25], [amplitude*3, len(other)-2, 2.5]))
        width = float(fitted.x[2])
        orthogonal_error = np.linalg.norm(fitted.fun)/max(np.linalg.norm(y), 1e-30)
        # Physical electrode pitch in stored Zeta config: ~4.058mm both axes.
        pitches = (81.15/20, 117.67/29)
        width *= pitches[1-axis]/pitches[axis]
        fits = [fixed_width_fit(profile, width*factor) for factor in (.75, 1, 1.25)]
        centers = np.array([v[0] for v in fits])
        uncertainty = float(np.ptp(centers))
        trusted = (fitted.success and orthogonal_error < .15 and
                   .26 < fitted.x[2] < 2.49 and
                   all(v[1] < .15 and not v[2] for v in fits) and uncertainty < .25)
        result.append((axis, (centers[1]/(len(profile)-1), uncertainty,
                             width, trusted), 'fit'))
    return result


def self_test():
    xx, yy = np.indices((21, 30))
    signal = 80*np.exp(-.5*(((xx-18.7)/.8)**2+((yy-14.2)/.8)**2))
    fits = estimate(signal)
    fit = next(v for axis, v, reason in fits if axis == 0)
    assert abs(fit[0]*20-18.7) < .06, fit
    corner = 80*np.exp(-.5*(((xx-19)/.8)**2+((yy-1)/.8)**2))
    assert all(v is None for axis, v, reason in estimate(corner))
    # Scaling signal amplitude alone should not move the estimated center.
    fit2 = next(v for axis, v, reason in estimate(signal*.4) if axis == 0)
    assert abs(fit2[0]-fit[0]) < .002
    print('synthetic center, corner abstention, amplitude invariance: PASS')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('raw', nargs='?')
    parser.add_argument('browser', nargs='?')
    parser.add_argument('--self-test', action='store_true')
    args = parser.parse_args()
    if args.self_test:
        self_test()
        return
    if not args.raw or not args.browser:
        parser.error('raw and browser are required')
    frames = capture.read_frames(args.raw)
    with open(args.browser) as stream:
        data = json.load(stream)
    geometry = data['geometry']
    counts = dict(fits=0, trusted=0, orthogonal_edge=0)
    errors, spreads = [], []
    print('contact panel axis fitted/trusted/abstained error_px jitter_p90_p10_px median_width sensitivity_electrodes')
    for row in data['rows']:
        if row['end'] != 'pointerup' or row['multitouch']:
            continue
        target = row['target']
        start = geometry['timeOrigin']+row['samples'][0][0]
        end = geometry['timeOrigin']+row['samples'][-1][0]
        if end-start > 900:
            end = start+900
            start += 300
        values, abstained = {0: [], 1: []}, [0, 0]
        for time, rid, matrix in frames:
            if rid != (0x3c, 0x0a)[target['panel']] or not start <= time <= end:
                continue
            signal = np.maximum(np.median(matrix)-matrix.astype(float), 0)
            if signal.max() < 16:
                continue
            for axis, fit, reason in estimate(signal):
                if fit is None:
                    abstained[axis] += 1
                    counts['orthogonal_edge'] += 1
                else:
                    values[axis].append(fit)
                    counts['fits'] += 1
                    counts['trusted'] += int(fit[3])
        for axis in (0, 1):
            if not values[axis]:
                if abstained[axis]:
                    print(row['index']+1, target['panel'], 'xy'[axis],
                          '0/0/'+str(abstained[axis]), 'ABSTAIN')
                continue
            v = np.array(values[axis])
            scale = geometry['width']/2 if axis == 0 else geometry['height']
            goal = target['x']*2-target['panel'] if axis == 0 else target['y']
            error = (np.median(v[:, 0])-goal)*scale
            spread = np.ptp(np.percentile(v[:, 0], [10, 90]))*scale
            errors.append(abs(error))
            spreads.append(spread)
            print(row['index']+1, target['panel'], 'xy'[axis],
                  f'{len(v)}/{int(v[:, 3].sum())}/{abstained[axis]}',
                  round(error, 2), round(spread, 2),
                  round(float(np.median(v[:, 2])), 3),
                  round(float(np.median(v[:, 1])), 3))
    print('counts', counts)
    if errors:
        print('all fitted contact-axis median/max abs error', np.round([np.median(errors), max(errors)], 2))
        print('all fitted contact-axis median/max jitter', np.round([np.median(spreads), max(spreads)], 2))


if __name__ == '__main__':
    main()

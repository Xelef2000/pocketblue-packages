#!/usr/bin/env python3
"""Contact-balanced edge calibration experiment with separate-session validation.

Learn from Sep11 insets only. Features come from measured signal, never target
coordinates. Compare small regularized linear models, report jitter and errors;
no live configuration changes or inference of pressure from amplitude alone.
"""
import importlib.util
import json
from pathlib import Path

import numpy as np
from scipy.optimize import isotonic_regression

spec = importlib.util.spec_from_file_location('capture', Path(__file__).with_name('analyze-d6-edge-capture.py'))
capture = importlib.util.module_from_spec(spec)
spec.loader.exec_module(capture)


def features(matrix):
    s = np.maximum(np.median(matrix)-matrix.astype(float), 0)
    peak = s.max()
    if peak < 16:
        return None
    # Side choice depends only on measured signal.
    marginal = s[:, 1:-1].sum(axis=1)
    side = int(marginal.argmax() > 10)
    if side:
        s = s[::-1]
        marginal = marginal[::-1]
    if marginal[1] <= 0 or marginal.argmax() > 3:
        return None
    weak_center = np.dot(np.arange(21), marginal)/marginal.sum()
    profile = s[1:5, 1:-1].sum(axis=0)
    coord = np.arange(len(profile))
    center = np.dot(coord, profile)/profile.sum()
    width = np.sqrt(np.dot((coord-center)**2, profile)/profile.sum())
    return side, np.array([weak_center, peak/100, width,
                           marginal[2]/marginal[1], marginal[3]/marginal[1]])


def contacts(raw, browser):
    frames = capture.read_frames(raw)
    with open(browser) as stream:
        b = json.load(stream)
    result = []
    for row in b['rows']:
        if row['end'] != 'pointerup' or row['multitouch']:
            continue
        target = row['target']
        goal = target['x']*2-target['panel']
        if .15 < goal < .85:
            continue
        start = b['geometry']['timeOrigin']+row['samples'][0][0]
        end = b['geometry']['timeOrigin']+row['samples'][-1][0]
        if end-start > 900:
            end = start+900
            start += 300
        observed = [features(m) for t, rid, m in frames
                    if rid == (0x3c, 0x0a)[target['panel']] and start <= t <= end]
        observed = [f for f in observed if f is not None]
        if len(observed) < 3:
            continue
        if len({v[0] for v in observed}) != 1:
            continue
        side = observed[0][0]
        result.append(dict(index=row['index']+1, panel=target['panel'],
                           x=np.array([v[1] for v in observed]),
                           goal=(1-goal if side else goal)*20,
                           scale=b['geometry']['width']/40))
    return result


def main():
    prefix = Path(__file__).resolve().parents[1]/'artifacts'
    sets = {
        'train': ('duo2-edge-insets-20260911.bin', 'duo2-touch-edges-2026-09-11T12-18-08.634Z.json'),
        'upper': ('duo2-r33-touchupper-sw-raw-20260921.bin', 'duo2-touch-edges-2026-09-21T11-31-25.564Z.json'),
        'holds': ('duo2-r33-touchhold-v2-raw-20260921.bin', 'duo2-touch-edges-2026-09-21T12-46-02.914Z.json'),
        'trace': ('duo2-r33-touchtrace-raw-20260921.bin', 'duo2-touch-edges-2026-09-21T14-12-49.462Z.json'),
        'pressure': ('duo2-r33-touchpressure-raw-20260922.bin', 'duo2-touch-edges-2026-09-22T06-12-03.318Z.json'),
    }
    datasets = {name: contacts(prefix/raw, prefix/browser) for name, (raw, browser) in sets.items()}
    # New experiment: hold-session labels also train this model. Upper, trace,
    # and pressure remain separate validation sessions, NOT training data.
    training = datasets['train']+datasets['holds']
    groups = {}
    for r in training:
        groups.setdefault(float(np.median(r['x'][:, 0])), []).append(r['goal'])
    knots = np.array(sorted(groups))
    targets = np.array([np.mean(groups[k]) for k in knots])
    curve = isotonic_regression(targets, weights=np.array([len(groups[k]) for k in knots])).x
    print('POOLED monotone training=old insets+holds', list(zip(knots.round(4), curve.round(4))))
    for dataset, rows in datasets.items():
        errors, spreads = [], []
        for r in rows:
            values = np.interp(r['x'][:, 0], knots, curve)
            error = (np.median(values)-r['goal'])*r['scale']
            spread = np.ptp(np.percentile(values, [10, 90]))*r['scale']
            errors.append(abs(error)); spreads.append(spread)
            print('pooled', dataset, r['index'], r['panel'], round(error, 2), round(spread, 2))
        print('pooled', dataset, 'contacts', len(rows), 'median/max error', np.round([np.median(errors),max(errors)],2),
              'median/max jitter', np.round([np.median(spreads),max(spreads)],2))
    for name, columns in [('centroid', [0]), ('centroid-strength', [0, 1]),
                          ('centroid-strength-width', [0, 1, 2]),
                          ('tail-strength-width', [1, 2, 3, 4])]:
        training = datasets['train']
        x = np.array([np.median(r['x'], axis=0)[columns] for r in training])
        y = np.array([r['goal'] for r in training])
        mean, scale = x.mean(axis=0), np.maximum(x.std(axis=0), 1e-6)
        z = np.column_stack([np.ones(len(x)), (x-mean)/scale])
        penalty = np.eye(z.shape[1]); penalty[0, 0] = 0
        coefficients = np.linalg.solve(z.T@z+penalty, z.T@y)
        print('MODEL', name, 'training contacts', len(training), 'coefficients', coefficients.round(4))
        for dataset, rows in datasets.items():
            errors, spreads = [], []
            for r in rows:
                xx = r['x'][:, columns]
                values = np.column_stack([np.ones(len(xx)), (xx-mean)/scale])@coefficients
                error = (np.median(values)-r['goal'])*r['scale']
                spread = np.ptp(np.percentile(values, [10, 90]))*r['scale']
                errors.append(abs(error)); spreads.append(spread)
                print(dataset, r['index'], r['panel'], 'error/spread', round(error, 2), round(spread, 2))
            print(dataset, 'contacts', len(rows), 'median/max error', np.round([np.median(errors), max(errors)], 2),
                  'median/max jitter', np.round([np.median(spreads), max(spreads)], 2))


if __name__ == '__main__':
    main()

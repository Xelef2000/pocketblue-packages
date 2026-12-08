#!/usr/bin/env python3
"""Fit a slope-limited right-edge curve on actual IPTSD weak-centroid replay.

Offline only. Train old insets+holds, validate upper grid and pressure capture.
Bound gain to prevent a near-singular inverse; report error/jitter tradeoff.
"""
import importlib.util
from pathlib import Path
import numpy as np
from scipy.optimize import minimize, LinearConstraint

spec = importlib.util.spec_from_file_location('generalization', Path(__file__).with_name('test-d6-touch-edge-generalization.py'))
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def main():
    a = Path(__file__).resolve().parents[1]/'artifacts'
    files = {
        'insets': ('duo2-touch-edges-2026-09-11T12-18-08.634Z.json', 'touch-insets-replay-weak-20260921.txt'),
        'holds': ('duo2-touch-edges-2026-09-21T12-46-02.914Z.json', 'touch-hold-v2-weak-20260921.txt'),
        'upper': ('duo2-touch-edges-2026-09-21T11-31-25.564Z.json', 'touch-replay-weak-20260921.txt'),
        'pressure': ('duo2-touch-edges-2026-09-22T06-12-03.318Z.json', 'touch-pressure-weak-replay-20260922.txt'),
    }
    data = {key: [r for r in module.contacts(a/b, a/c) if r['target'] >= .85]
            for key, (b, c) in files.items()}
    training = data['insets']+data['holds']
    x = np.array([1-np.median(r['x']) for r in training])
    y = np.array([1-r['target'] for r in training])
    knots = np.array([0, .025, .03, .04, .05, .06, .08, .1, .15, .2])
    delta = np.diff(knots)
    operator = np.diff(np.eye(len(knots)), axis=0)/delta[:, None]
    for gain in (2., 3., 4.):
        def loss(values):
            error = np.interp(x, knots, values)-y
            slope = np.diff(values)/delta
            return np.sum(error**2)+.0001*np.sum(np.diff(slope)**2)
        bounds = [(0,0)]+[(0,.2)]*(len(knots)-2)+[(.2,.2)]
        result = minimize(loss, knots, method='SLSQP', bounds=bounds,
                          constraints=[LinearConstraint(operator, 0, gain)],
                          options={'ftol': 1e-12, 'maxiter': 1000})
        if not result.success:
            raise RuntimeError(result.message)
        curve = result.x
        assert np.min(operator@curve) >= -1e-6
        assert np.max(operator@curve) <= gain+1e-6
        print('gain', gain, 'knots', list(zip(knots.tolist(), curve.round(7).tolist())))
        for name, rows in data.items():
            errors, spreads = [], []
            for r in rows:
                values = 1-np.interp(1-r['x'], knots, curve)
                error = (np.median(values)-r['target'])*r['scale']
                spread = np.ptp(np.percentile(values, [10,90]))*r['scale']
                errors.append(abs(error)); spreads.append(spread)
                print(name, r['index'], r['panel'], 'error/spread', round(error,2), round(spread,2))
            print('SUMMARY', gain, name, len(rows), 'error median/max', np.round([np.median(errors),max(errors)],2),
                  'spread median/max', np.round([np.median(spreads),max(spreads)],2))


if __name__ == '__main__':
    main()

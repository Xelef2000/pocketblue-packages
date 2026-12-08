#!/usr/bin/env python3
"""Compare raw signal within guided light/firmer/light fixed-position holds.

Guidance is requested pressure, not a measurement of actual force or position.
Use middle portions of each phase to avoid prompt-transition motion.
"""
import argparse
import importlib.util
import json
from pathlib import Path

import numpy as np

spec = importlib.util.spec_from_file_location(
    'capture', Path(__file__).with_name('analyze-d6-edge-capture.py'))
capture = importlib.util.module_from_spec(spec)
spec.loader.exec_module(capture)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('raw')
    parser.add_argument('browser')
    args = parser.parse_args()
    frames = capture.read_frames(args.raw)
    with open(args.browser) as stream:
        b = json.load(stream)
    if not b.get('touchPressureMode'):
        raise SystemExit('Not a pressure capture')
    print('accepted', len(b['rows']), 'rejected', len(b.get('rejected', [])), 'geometry', b['geometry'])
    print('contact panel target phase frames peak weak_center_x centroid12_x inward_ratios orthogonal_width browser_last_xy')
    for row in b['rows']:
        if row['end'] != 'pointerup' or row['multitouch']:
            print('INVALID', row['index']+1)
            continue
        origin = b['geometry']['timeOrigin']
        phases = row.get('guidance', [])
        target = row['target']
        goal = target['x']*2-target['panel']
        summaries = []
        for i, phase in enumerate(phases[:-1]):
            start = origin+phase['time']+500
            end = origin+phases[i+1]['time']-300
            values = []
            for time, rid, matrix in frames:
                if rid != (0x3c, 0x0a)[target['panel']] or not start <= time <= end:
                    continue
                s = np.maximum(np.median(matrix)-matrix.astype(float), 0)
                if s.max() < 16:
                    continue
                p = s.sum(axis=1)
                clipped = np.maximum(s-12, 0).sum(axis=1)
                if clipped.sum() <= 0:
                    continue
                center = np.dot(np.arange(21), p)/p.sum()/20
                c12 = np.dot(np.arange(21), clipped)/clipped.sum()/20
                # Ratios are always from the RIGHT edge, this test's edge side.
                tail = p[::-1]
                ratios = tail[2:4]/tail[1] if tail[1] else np.full(2, np.nan)
                orth = s[1:-1, :].sum(axis=0)
                y = np.arange(30)
                mu = np.dot(y, orth)/orth.sum()
                width = np.sqrt(np.dot((y-mu)**2, orth)/orth.sum())
                values.append([s.max(), center, c12, *ratios, width])
            if not values:
                print(row['index']+1, phase['phase'], 'NO RAW DATA')
                continue
            array = np.array(values)
            med = np.array([np.median(column[np.isfinite(column)])
                            if np.isfinite(column).any() else np.nan
                            for column in array.T])
            summaries.append(med)
            samples = [v for v in row['samples'] if origin+v[0] <= end]
            last = np.round(samples[-1][1:3], 2).tolist() if samples else None
            print(row['index']+1, target['panel'], round(goal, 3), phase['phase'],
                  len(values), np.round(med, 4).tolist(), last)
        if len(summaries) == 3:
            v = np.array(summaries)
            print('phase-range', row['index']+1, 'peak', round(float(np.ptp(v[:, 0])), 2),
                  'weak-center-px', round(float(np.ptp(v[:, 1])*b['geometry']['width']/2), 2),
                  'centroid12-px', round(float(np.ptp(v[:, 2])*b['geometry']['width']/2), 2))


if __name__ == '__main__':
    main()

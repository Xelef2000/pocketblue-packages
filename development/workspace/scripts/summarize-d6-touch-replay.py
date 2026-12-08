#!/usr/bin/env python3
"""Compare detector-only replay medians with browser targets; not full event replay."""
import argparse
import json
import numpy as np

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('browser')
parser.add_argument('replays', nargs='+')
parser.add_argument('--mapping', choices=('current', 'geometry'), default='current',
                    help='geometry tests the stored Zeta centered extents only; not the full stock pipeline')
args = parser.parse_args()
with open(args.browser) as stream:
    capture = json.load(stream)
g = capture['geometry']
xcurve = [(0,0),(.025,.05),(.170,.2),(.480,.5),(.8,.8),(.916,.9),(.968,.95),(.975,.985),(1,1)]
ycurve = [(0,0),(.017,.025),(.03,.05),(.065,.075),(.095,.1),(.145,.15),(1,1)]
for path in args.replays:
    with open(path) as stream:
        frames = [list(map(float, line.split())) for line in stream]
    errors = []
    print(path)
    print('contact panel target_local_xy n median_error_px spread_p90_p10_px')
    for row in capture['rows']:
        target = row['target']
        start = g['timeOrigin'] + row['samples'][0][0]
        end = g['timeOrigin'] + row['samples'][-1][0]
        # Exclude ambiguous multiple-contact frames, not select the closest target.
        positions = [r[3:5] for r in frames if r[1] == target['panel'] and
                     r[2] == 1 and start <= r[0]/1e6 <= end]
        if not positions:
            print(row['index']+1, 'NO SINGLE CONTACT'); continue
        xy = np.array(positions)
        if args.mapping == 'geometry':
            # Independent affine hypothesis from stored physical extents, not
            # fitted to these targets. Deliberately replaces empirical curves.
            xy = np.clip((xy - .5) * np.array([8115/8518, 11767/12020]) + .5, 0, 1)
        else:
            for axis, curve in enumerate((xcurve,ycurve)):
                xy[:,axis] = np.interp(xy[:,axis], *zip(*curve))
        xy[:,0] = (xy[:,0]+target['panel'])*g['width']/2
        xy[:,1] *= g['height']
        error = np.median(xy,axis=0)-[target['x']*g['width'], target['y']*g['height']]
        errors.append(error)
        spread = np.percentile(xy,90,axis=0)-np.percentile(xy,10,axis=0)
        print(row['index']+1,target['panel'],
              np.round([target['x']*2-target['panel'], target['y']],3),
              len(xy),np.round(error,2),np.round(spread,2))
    print('median absolute errors XY:', np.median(np.abs(errors),axis=0).round(2))

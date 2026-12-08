#!/usr/bin/env python3
"""Compare held browser position and detector-only replay after settling.

Browser PointerEvents are sparse: use last known state, not an event-count
weighted mean. Detector results omit tracking/validation/compositor.
"""
import argparse
import json
import numpy as np

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('browser')
parser.add_argument('replay')
args = parser.parse_args()
with open(args.browser) as stream:
    data = json.load(stream)
with open(args.replay) as stream:
    frames = [list(map(float, line.split())) for line in stream]
g = data['geometry']
curves = (
    [(0,0),(.025,.05),(.17,.2),(.48,.5),(.8,.8),(.916,.9),(.968,.95),(.975,.985),(1,1)],
    [(0,0),(.017,.025),(.03,.05),(.065,.075),(.095,.1),(.145,.15),(1,1)],
)
print('index panel duration_ms first_error_px held_500ms_error_px settled_detector_error_px p90_p10_px')
for row in data['rows']:
    samples = np.array(row['samples'])
    elapsed = samples[:,0]-samples[0,0]
    if row['end'] != 'pointerup' or row['multitouch'] or elapsed[-1]<1000:
        print(row['index']+1,'EXCLUDED'); continue
    target = row['target']
    point = np.array([target['x']*g['width'],target['y']*g['height']])
    start = g['timeOrigin']+samples[0,0]
    xy = np.array([r[3:5] for r in frames if r[1]==target['panel'] and r[2]==1
                   and start+300 <= r[0]/1e6 <= start+900])
    if not len(xy):
        print(row['index']+1,'NO SETTLED RAW'); continue
    for axis, curve in enumerate(curves):
        xy[:,axis] = np.interp(xy[:,axis],*zip(*curve))
    xy[:,0] = (xy[:,0]+target['panel'])*g['width']/2
    xy[:,1] *= g['height']
    held = samples[elapsed<=500][-1,1:3]
    print(row['index']+1,target['panel'],round(elapsed[-1]),
          (samples[0,1:3]-point).round(2).tolist(),(held-point).round(2).tolist(),
          (np.median(xy,axis=0)-point).round(2).tolist(),
          (np.percentile(xy,90,axis=0)-np.percentile(xy,10,axis=0)).round(2).tolist())

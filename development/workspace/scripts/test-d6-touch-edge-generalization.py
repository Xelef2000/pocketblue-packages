#!/usr/bin/env python3
"""Offline per-panel weak-centroid calibration with disjoint validation.

Train only on old isolated inset contact medians; evaluate newer captures.
Not a driver patch. Report jitter amplification as well as target error.
"""
import argparse
import json
import numpy as np
from scipy.optimize import isotonic_regression


def contacts(browser, replay):
    with open(browser) as stream:
        data = json.load(stream)
    with open(replay) as stream:
        frames = [list(map(float, line.split())) for line in stream]
    g = data['geometry']
    result = []
    for r in data['rows']:
        if r['end']!='pointerup' or r['multitouch']:
            continue
        start = g['timeOrigin']+r['samples'][0][0]
        end = g['timeOrigin']+r['samples'][-1][0]
        x = np.array([f[3] for f in frames if f[1]==r['target']['panel'] and
                      f[2]==1 and start<=f[0]/1e6<=end])
        if len(x)<3:
            continue
        result.append(dict(index=r['index']+1,panel=r['target']['panel'],x=x,
            target=r['target']['x']*2-r['target']['panel'],scale=g['width']/2))
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('training_browser')
    p.add_argument('training_replay')
    p.add_argument('validation_browser')
    p.add_argument('validation_replay')
    a=p.parse_args()
    training=contacts(a.training_browser,a.training_replay)
    curves={}
    for panel in (0,1):
        knots=[(0.,0.),(.17,.20),(.48,.50),(.80,.80),(1.,1.)]
        for low,high in ((0,.17),(.80,1)):
            subset=[r for r in training if r['panel']==panel and
                    low<r['target']<high and low<float(np.median(r['x']))<high]
            groups={}
            for r in subset:
                groups.setdefault(float(np.median(r['x'])),[]).append(r['target'])
            xs=np.array(sorted(groups))
            if len(xs)<2:
                raise ValueError('Insufficient independent training positions')
            ys=np.array([np.mean(groups[x]) for x in xs])
            fitted=isotonic_regression(ys,weights=np.array([len(groups[x]) for x in xs])).x
            knots.extend(zip(xs,fitted))
        curves[panel]=sorted(knots)
        print('panel',panel,'training knots',curves[panel])
    errors=[]
    spreads=[]
    for r in contacts(a.validation_browser,a.validation_replay):
        if .17<r['target']<.80:
            continue
        values=np.interp(r['x'],*zip(*curves[r['panel']]))
        error=(np.median(values)-r['target'])*r['scale']
        spread=np.ptp(np.percentile(values,[10,90]))*r['scale']
        errors.append(abs(error));spreads.append(spread)
        print('contact',r['index'],'panel',r['panel'],'target',round(r['target'],3),
              'signed_error_px',round(error,2),'p90_p10_px',round(spread,2))
    print('held-out median/max absolute error',np.round([np.median(errors),max(errors)],2))
    print('held-out median/max spread',np.round([np.median(spreads),max(spreads)],2))


if __name__=='__main__':
    main()

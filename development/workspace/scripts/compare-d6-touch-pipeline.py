#!/usr/bin/env python3
"""Compare held evdev/browser states; refuse dropped-event captures.

Uses receipt timestamps for alignment, not a claim of exact event latency.
Requires default two-panel side-by-side layout and fullscreen browser.
"""
import argparse
import json
import numpy as np

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('browser')
parser.add_argument('evdev')
args = parser.parse_args()
with open(args.browser) as stream:
    browser = json.load(stream)
g = browser['geometry']
states = {}
frames = [[], []]
with open(args.evdev) as stream:
    for line in stream:
        r = json.loads(line)
        if r['kind'] == 'initial':
            states[r['device']] = dict(panel=int(' right ' in r['name']),
                slot=r['slot'][0], values=r['positions'],x=r['x'],y=r['y'])
            continue
        s = states[r['device']]
        sec,usec,typ,code,value = r['event']
        if typ == 0 and code == 3:
            raise SystemExit('SYN_DROPPED: capture unsuitable without resynchronization')
        if typ == 3:
            if code == 0x2f:
                s['slot'] = value
            elif str(code) in s['values']:
                s['values'][str(code)][s['slot']] = value
        if typ == 0 and code == 0:
            points = []
            for slot,tracking_id in enumerate(s['values']['57']):
                if tracking_id < 0:
                    continue
                x = (s['values']['53'][slot]-s['x'][1])/(s['x'][2]-s['x'][1])
                y = (s['values']['54'][slot]-s['y'][1])/(s['y'][2]-s['y'][1])
                points.append([(s['panel']+x)*g['width']/2,y*g['height']])
            frames[s['panel']].append((r['ns']/1e6,points))
print('accepted',len(browser['rows']),'rejected',len(browser.get('rejected',[])))
print('target offset_ms browser_error_xy evdev_error_xy browser_minus_evdev_xy')
for row in browser['rows']:
    samples = np.array(row['samples'])
    if row['end'] != 'pointerup' or row['multitouch']:
        print(row['index']+1,'INVALID'); continue
    start = g['timeOrigin']+samples[0,0]
    target = np.array([row['target']['x']*g['width'],row['target']['y']*g['height']])
    for offset in (100,500,900):
        if samples[-1,0]-samples[0,0]<offset:
            continue
        b = samples[samples[:,0]<=samples[0,0]+offset][-1,1:3]
        earlier = [(t,p) for t,p in frames[row['target']['panel']] if t<=start+offset]
        if not earlier or len(earlier[-1][1]) != 1:
            print(row['index']+1,offset,'NO SINGLE ACTIVE SLOT'); continue
        e = np.array(earlier[-1][1][0])
        print(row['index']+1,offset,(b-target).round(2).tolist(),
              (e-target).round(2).tolist(),(b-e).round(2).tolist())

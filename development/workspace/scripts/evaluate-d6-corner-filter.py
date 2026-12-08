#!/usr/bin/env python3
"""Offline filters on recorded evdev coordinates, never modifies the device.

Corner gate is a geometric proxy, not the driver's truncated-window state.
Coordinates are nominal landscape CSS pixels. Steps include hand movement.
This deliberately evaluates extra filtering AFTER existing r26 filtering.
"""
import argparse
import collections
import json
import math


class Filter:
    def __init__(self, kind):
        self.kind = kind
        self.previous = None

    def update(self, point):
        old = self.previous
        if old is None:
            out = point
        elif self.kind == 'mean2':
            out = tuple((a+b)/2 for a,b in zip(old,point))
        elif self.kind == 'ema065':
            out = tuple(.35*a+.65*b for a,b in zip(old,point))
        else:
            # Bounded one-pixel radial deadband; preserves a static bias.
            distance = math.dist(old, point)
            gain = max(0, 1-1/max(distance,1e-12))
            out = tuple(a+gain*(b-a) for a,b in zip(old,point))
        self.previous = point if self.kind == 'mean2' else out
        return out


def quantile(values,q):
    return round(sorted(values)[int(q*(len(values)-1))],3) if values else None


def evaluate(path):
    filters = {name:Filter(name) for name in ('mean2','ema065','deadband1')}
    stats = collections.defaultdict(list)
    state = {}
    proximity = False
    last = None
    keys = collections.Counter()
    for line in open(path):
        ns,sec,usec,typ,code,value = json.loads(line)
        if typ == 1:
            keys[(code,value)] += 1
            if code == 320:
                proximity = bool(value)
                if not proximity:
                    last = None
                    for f in filters.values(): f.previous = None
        if typ == 3: state[code] = value
        if typ != 0 or code != 0 or not proximity or 0 not in state or 1 not in state:
            continue
        t = sec+usec/1e6
        x,y = state[0]/9600, state[1]/7200
        panel = int(x >= .5)
        # Last 3% of panel width and height; deliberately excludes inward holds.
        corner = (x-panel*.5)*2 >= .97 and y >= .97
        point = (x*1344,y*946)
        contiguous = last and 0 < t-last[0] < .025 and panel == last[1] and corner == last[2]
        output = {}
        for name,f in filters.items():
            if not contiguous or not corner: f.previous = None
            output[name] = f.update(point) if corner else point
        if contiguous and corner:
            for axis in (0,1):
                stats[(panel,'baseline',axis)].append(abs(point[axis]-last[3][axis]))
                for name in filters:
                    stats[(panel,name,axis)].append(abs(output[name][axis]-last[4][name][axis]))
            for name in filters:
                stats[(panel,name,'displacement')].append(math.dist(point,output[name]))
        last = (t,panel,corner,point,output)
    print(path, 'key_transitions',dict(keys))
    for key,values in sorted(stats.items(),key=lambda item:str(item[0])):
        print(key,'n',len(values),'p95',quantile(values,.95),'max',round(max(values),3))


def synthetic():
    for name in ('mean2','ema065','deadband1'):
        for speed in (20,100,500):
            f = Filter(name)
            for i in range(200):
                x=i*speed/67
                out=f.update((x,0))[0]
            print('ramp',name,speed,'px/s','lag_ms',round((x-out)/speed*1000,2))


if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('events',nargs='+')
    for path in p.parse_args().events: evaluate(path)
    synthetic()

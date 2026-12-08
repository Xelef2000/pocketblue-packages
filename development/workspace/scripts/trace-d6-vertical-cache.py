#!/usr/bin/env python3
"""Group-aligned vertical cache model; receipt time approximates decoder time.

Not full IPTSD replay. Uses Python interpolation and models cache/corner EMA;
does not reproduce pressure, horizontal smoothing, compositor or evdev timing.
"""
import argparse
import importlib.util
import json
import math
from pathlib import Path
import statistics
import struct

spec = importlib.util.spec_from_file_location('p', Path(__file__).with_name('analyze-d6-pen-positions.py'))
p = importlib.util.module_from_spec(spec)
spec.loader.exec_module(p)


def vertical_position(row, exponent=None):
    baseline = p.interpolate(row, peak_phase=True)
    # Experimental coordinate-only taper, before existing endpoint clamp.
    real, imag = row[2:11], row[11:20]
    if exponent is None or real[5] != 0 or imag[5] != 0 or real[3] == imag[3] == 0 or not math.isfinite(baseline):
        return baseline
    amp = math.hypot(real[4], imag[4])
    projected = [(real[4]*real[i]+imag[4]*imag[i])/amp for i in (2,3,4)]
    a,b,c = [v**-.7 for v in projected]
    d = (a-c)/(2*(a-2*b+c))
    a,b,c = [v**exponent for v in projected]
    if a+c <= 2*b:
        return baseline
    candidate = (a-c)/(2*(a-2*b+c))
    weight = max(0, min(1, (d-.5)/.5))
    adjusted = d+(candidate-d)*weight*weight*(3-2*weight)
    return row[20]+3+max(-.5, min(1, adjusted))


def trace(path, bottom_exponent=None):
    cache = previous = meta = primary_group = None
    proximity = False
    frames = []
    row = struct.Struct('<II9h9h4b')
    edge = lambda r: r[5] == r[14] == 0 or r[7] == r[16] == 0
    with open(path, 'rb') as stream:
        while header := stream.read(10):
            ns, length = struct.unpack('<QH', header)
            data = stream.read(length)
            if len(data) != length:
                raise ValueError('Truncated raw capture')
            t = ns / 1e6
            for kind, b in p.module.reports(data, 3, 3+struct.unpack_from('<I', data, 3)[0]):
                if kind == 0x5f:
                    meta = struct.unpack_from('<IBB', b)
                if kind != 0x5c or b[9] not in (6, 7):
                    continue
                group = meta[0] if meta and meta[1:] == (b[5], b[9]) else None
                if b[4] < 2:
                    cache = None
                    if b[9] == 6:
                        previous, proximity = None, False
                    continue
                v = row.unpack_from(b, 12)
                h = row.unpack_from(b, 12+b[4]*48)
                y = vertical_position(v, bottom_exponent) / 29
                x = (p.interpolate(h, edge_extension=.5, peak_phase=True)+.5)/42
                strong = min(v[1], h[1]) > 2000
                valid = strong and math.isfinite(y) and math.isfinite(x)
                key = v[20]+256*h[20]
                if b[9] == 7:
                    cache = None
                    if proximity and valid and edge(v) and group is not None and group == primary_group and 0 <= y <= 1:
                        cache = (group, key, t, y)
                    continue
                if strong:
                    primary_group = group
                if not valid:
                    cache, previous, proximity = None, None, False
                    continue
                proximity = True
                use_cache = bool(edge(v) and cache and group is not None and
                                 (group-cache[0]) % 2**32 == 1 and key == cache[1] and
                                 0 <= t-cache[2] <= 50)
                selected = cache[3] if use_cache else y
                filtered = max(0, min(1, selected))
                corner = edge(v) and edge(h)
                if corner and group is not None:
                    if previous and previous[1] == key and (group-previous[0]) % 2**32 == 1 and 0 < t-previous[2] <= 25:
                        filtered = .65*filtered+.35*previous[3]
                    previous = (group, key, t, filtered)
                else:
                    previous = None
                frames.append({'ms':t, 'panel':int(data[0] in (11,13,26)), 'group':group,
                               'primary':y, 'selected':selected, 'filtered':filtered,
                               'cache':use_cache, 'age':t-cache[2] if use_cache else None,
                               'corner':corner})
    return frames


parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('raw')
parser.add_argument('browser')
parser.add_argument('--bottom-exponent', type=float, help='Offline tapered bottom fit; no live changes')
args = parser.parse_args()
frames = trace(args.raw, args.bottom_exponent)
targets = json.loads(Path(args.browser).read_text())
top = -.0063425004482269287
for target in targets['rows']:
    s, t = target['samples'][0], target['target']
    if t['y'] < .97:
        continue
    near = [f for f in frames if f['panel'] == t['panel'] and abs(f['ms']-s[8]) <= 30]
    if not near:
        continue
    selected = min(near, key=lambda f:abs(f['ms']-s[8]))
    errors = {k: round(((selected[k]-top)/(1-top)-t['y'])*targets['geometry']['height'], 3)
              for k in ('primary', 'selected', 'filtered')}
    print(json.dumps({'target':target['index']+1, 'panel':t['panel'], 'y':t['y'],
                      'browser_error':round(s[2]-t['y']*targets['geometry']['height'],3),
                      'lag_ms':round(selected['ms']-s[8],3), 'cache':selected['cache'],
                      'cache_age_ms':selected['age'], 'corner':selected['corner'],
                      'errors':errors, 'near_count':len(near),
                      'near_primary_saturated':sum(f['primary']>=1 for f in near),
                      'near_selected_saturated':sum(f['selected']>=1 for f in near)}))

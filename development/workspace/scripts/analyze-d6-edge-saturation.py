#!/usr/bin/env python3
"""Inspect unclamped horizontal fits near target taps; read-only, not replay.

Receipt-time nearest Type7 report is an estimate, not the exact output report.
Exponent variants are diagnostics, not calibrated or validated replacements.
"""
import argparse
import importlib.util
import json
import math
from pathlib import Path
import struct

spec = importlib.util.spec_from_file_location('p', Path(__file__).with_name('analyze-d6-pen-positions.py'))
p = importlib.util.module_from_spec(spec)
spec.loader.exec_module(p)


def fit(row, exponent):
    real, imag = row[2:11], row[11:20]
    middle = 5 if real[3] == imag[3] == 0 else 3 if real[5] == imag[5] == 0 else 4
    amp = math.hypot(real[4],imag[4])
    if amp < 50:
        return None
    projected = [(real[4]*real[i]+imag[4]*imag[i])/amp for i in range(middle-1,middle+2)]
    if min(projected) <= 0:
        return None
    a,b,c = [x**exponent for x in projected]
    if a+c <= 2*b:
        return None
    delta = (a-c)/(2*(a-2*b+c))
    return middle,delta,row[20]+middle+delta,projected


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('raw');parser.add_argument('targets')
    args=parser.parse_args()
    row=struct.Struct('<II9h9h4b');frames=[]
    with open(args.raw,'rb') as stream:
        while header:=stream.read(10):
            ns,size=struct.unpack('<QH',header);data=stream.read(size)
            if len(data)!=size: raise ValueError('Truncated capture')
            for kind,b in p.module.reports(data,3,3+struct.unpack_from('<I',data,3)[0]):
                if kind!=0x5c or b[9]!=7 or b[4]<2:continue
                v=row.unpack_from(b,12);h=row.unpack_from(b,12+b[4]*48)
                if min(v[1],h[1])<=2000:continue
                frames.append((ns/1e6,data[0] in (11,13,26),h))
    targets=json.loads(Path(args.targets).read_text())
    for contact in targets['rows']:
        target=contact['target']; t=contact['samples'][0][8]
        near=[f for f in frames if f[1]==bool(target['panel']) and abs(f[0]-t)<80]
        if not near:continue
        f=min(near,key=lambda f:abs(f[0]-t));original=fit(f[2],-.7)
        if original is None:continue
        middle,delta,position,projected=original
        variants={}
        for exponent in (-.5,-.6,-.7,-.8,-.9):
            result=fit(f[2],exponent)
            variants[str(exponent)] = None if result is None else round(((result[2]+.5)/42-target['x'])*targets['geometry']['width'],2)
        adjusted=delta
        candidate=fit(f[2],-.8)
        if middle==3 and delta>.5 and candidate is not None:
            weight=max(0,min(1,(delta-.5)/.5))
            adjusted+=(candidate[1]-delta)*weight*weight*(3-2*weight)
        low=-1.5 if middle==5 else -.5
        high=1.5 if middle==3 else .5
        def error(d):
            coordinate=max(0,min(1,(f[2][20]+middle+max(low,min(high,d))+.5)/42))
            return round((coordinate-target['x'])*targets['geometry']['width'],2)
        print(json.dumps({'target':contact['index']+1,'panel':target['panel'],
              'local_x':round(target['x']*2-target['panel'],3),'middle':middle,
              'raw_delta':round(delta,4),'desired_delta':round(target['x']*42-.5-f[2][20]-middle,4),
              'baseline_clamped_error_px':error(delta),'tapered_clamped_error_px':error(adjusted),
              'unclamped_errors_px':variants,'receipt_delta_ms':round(f[0]-t,2)}))


if __name__=='__main__':main()

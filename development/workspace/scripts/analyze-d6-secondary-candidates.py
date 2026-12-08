#!/usr/bin/env python3
"""Read-only alternate secondary-position survey; no report-row semantics assumed.

Uses existing magnitude/fit requirements and paired rows within each report.
Offsets are relative transmitter estimates, not verified tip angles.
"""
import argparse
import collections
import importlib.util
import json
import math
from pathlib import Path
import statistics
import struct

spec=importlib.util.spec_from_file_location('p',Path(__file__).with_name('analyze-d6-pen-positions.py'))
p=importlib.util.module_from_spec(spec);spec.loader.exec_module(p)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('raw');parser.add_argument('--targets')
    args=parser.parse_args();row=struct.Struct('<II9h9h4b')
    stats=collections.Counter();valid=[];meta=None;paired={};agreement=[]
    cached={};primary_groups={};coverage=collections.Counter()
    with open(args.raw,'rb') as stream:
        while header:=stream.read(10):
            ns,size=struct.unpack('<QH',header);data=stream.read(size)
            if len(data)!=size:raise ValueError('Truncated capture')
            for kind,b in p.module.reports(data,3,3+struct.unpack_from('<I',data,3)[0]):
                if kind==0x5f:meta=struct.unpack_from('<IBB',b)
                if kind!=0x5c or b[9] not in (6,7) or b[4]<2:continue
                group=meta[0] if meta and meta[1:]==(b[5],b[9]) else None
                panel=data[0] in (11,13,26)
                if b[9]==6:primary_groups[panel]=group
                else:cached.pop(panel,None)  # Failed newer reports invalidate older candidates.
                v0=row.unpack_from(b,12);h0=row.unpack_from(b,12+b[4]*48)
                py=p.interpolate(v0,peak_phase=True);px=p.interpolate(h0,edge_extension=.5,peak_phase=True)
                if min(v0[1],h0[1])<=2000 or not(math.isfinite(px) and math.isfinite(py)):
                    cached.pop(panel,None)
                    continue
                direct=False
                for i in ((1,2) if b[9]==6 else (1,)):
                    if i>=b[4]:continue
                    key=(b[9],i);stats[key,'primary_ok']+=1
                    v=row.unpack_from(b,12+i*48);h=row.unpack_from(b,12+(b[4]+i)*48)
                    if min(v[1],h[1])<=10000:continue
                    stats[key,'strong']+=1
                    sy=p.interpolate(v);sx=p.interpolate(h,edge_extension=.5,peak_phase=True)
                    if not(math.isfinite(sx) and math.isfinite(sy)):continue
                    stats[key,'fit']+=1
                    if i==1:
                        if b[9]==6:direct=True
                        elif group is not None and primary_groups.get(panel)==group:
                            cached[panel]=(group,ns,v0[20],h0[20],sx-px,sy-py)
                    valid.append((ns/1e6,data[0] in (11,13,26),key,sx-px,sy-py))
                    if i==1 and group is not None:
                        pairkey=(data[0] in (11,13,26),group)
                        if b[9]==6:paired[pairkey]=(ns/1e6,sx-px,sy-py)
                        elif pairkey in paired:
                            old=paired.pop(pairkey)
                            if 0<=ns/1e6-old[0]<=8:
                                agreement.append(math.hypot(sx-px-old[1],sy-py-old[2]))
                if b[9]==6:
                    coverage['primary']+=1
                    if direct:coverage['direct']+=1
                    else:
                        previous=cached.get(panel)
                        if previous is not None and group is not None:
                            pg,when,vfirst,hfirst,dx,dy=previous
                            if ((group-pg)&0xffffffff)==1 and 0<=ns-when<=25_000_000:
                                coverage['fallback_group_age']+=1
                                if (vfirst,hfirst)==(v0[20],h0[20]):
                                    coverage['fallback_same_window']+=1
    print(args.raw)
    for key,value in sorted(stats.items()):print(key,value)
    print('previous-group row1 fallback model (25 ms, per panel):',dict(coverage))
    if agreement:
        agreement.sort()
        print('same-group Type6/7 row1 offset disagreement in antenna-index units',
              'n',len(agreement),'median',round(statistics.median(agreement),3),
              'p95',round(agreement[int(.95*(len(agreement)-1))],3))
    if args.targets:
        targets=json.loads(Path(args.targets).read_text())
        for r in targets['rows']:
            t=r['samples'][0][8];target=r['target'];result={}
            for key in ((6,1),(6,2),(7,1)):
                near=[v for v in valid if v[2]==key and v[1]==bool(target['panel']) and abs(v[0]-t)<=100]
                if near:result[str(key)]={'n':len(near),'dx':round(statistics.median(v[3] for v in near),3),'dy':round(statistics.median(v[4] for v in near),3)}
            print('target',r['index']+1,'angle',target['repeat'],result)


if __name__=='__main__':main()

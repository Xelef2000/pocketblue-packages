#!/usr/bin/env python3
"""Offline bit-exact initial segmentation checks; no device access."""
import dataclasses
import hashlib
import gzip
import json
import pathlib
import random
import struct
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'touch-re'))
from touch_segmentation import SegmentationProfile, segment_heat
from touch_packet import decode_touch_packet
from touch_detector_input import DetectorPacketInputs


def canonical(result):
    s = result.scan
    bits = lambda v: struct.unpack('<I', struct.pack('<f', v))[0]
    return dict(status=result.status, boundary_error=result.boundary_error,
        labels=list(s.labels), roots=list(s.roots), visited=s.visited,
        last_index=s.last_index, last_label=s.last_label, active_count=s.active_count,
        maximum_cells=s.maximum_cells, finalized=s.finalized, vectors=s.vectors,
        baseline=bits(s.baseline), pairs=[list(v) for v in s.pairs], pair_count=s.pair_count,
        components=[dict(dataclasses.asdict(b), moments=[bits(v) for v in b.moments],
                         bounds=list(b.bounds)) for b in s.components])


def main():
    binary, profile_path, output = sys.argv[1:4]
    profile = SegmentationProfile(**json.loads(pathlib.Path(profile_path).read_text())['profile']['segmentation'])
    rng = random.Random(20261110)
    queries, expected = [], []
    for index in range(700):
        width, height = rng.choice([(30,42),(3,3),(10,10),(30,21)])
        heat = bytearray([255] * ((height+1)*288))
        # Dense noise, isolated peaks, coherent blobs and boundary contacts.
        if index % 4 == 0:
            for y in range(height):
                for x in range(width): heat[y*288+x] = rng.randrange(256)
        elif index % 4 == 1:
            for _ in range(rng.randrange(1,30)):
                heat[rng.randrange(height)*288+rng.randrange(width)] = rng.randrange(180)
        elif index % 4 == 2:
            cx, cy = rng.randrange(width), rng.randrange(height)
            for y in range(height):
                for x in range(width): heat[y*288+x] = min(255, 80+12*((x-cx)**2+(y-cy)**2))
        q = dict(heat=list(heat), width=width, height=height, noise=rng.randrange(1000))
        if index % 7 == 0: q['blob_limit'] = rng.randrange(1,8)
        if index % 11 == 0: q['pair_capacity'] = rng.randrange(1,4)
        if index % 13 == 0: q['pixel_limit'] = rng.randrange(1,15)
        p = dataclasses.replace(profile, **{k:q[k] for k in ('blob_limit','pair_capacity','pixel_limit') if k in q})
        expected.append(canonical(segment_heat(heat,width=width,height=height,noise=q['noise'],profile=p)))
        queries.append(q)
    sampled = 0
    if len(sys.argv) > 4:
        pair_count = 0
        with gzip.open(sys.argv[4], 'rt') as source:
            for line in source:
                q = json.loads(line)
                if q.get('reset'):
                    stream = DetectorPacketInputs(panel_geometry=dict(dimension=30,row_count=21,left_or_top=1,vertical=True))
                    pair_count = 0
                    continue
                item = stream.push(decode_touch_packet(bytes.fromhex(q['hex'])))
                if item is None: continue
                pair_count += 1
                if pair_count % 100 != 1: continue
                q = dict(heat=list(item.heat),width=30,height=42,noise=max(item.noise,default=0))
                expected.append(canonical(segment_heat(item.heat,width=30,height=42,noise=q['noise'],profile=profile)))
                queries.append(q); sampled += 1
    payload=''.join(json.dumps(q,separators=(',',':'))+'\n' for q in queries)
    run=subprocess.run([binary,profile_path],input=payload,text=True,capture_output=True,check=True)
    actual=[json.loads(line) for line in run.stdout.splitlines()]
    assert len(actual)==len(expected)
    for i,(a,e) in enumerate(zip(actual,expected)):
        if a!=e:
            keys=[k for k in e if a.get(k)!=e[k]]
            raise AssertionError(f'case {i}: mismatched {keys}; '+str({k:(a.get(k),e[k]) for k in keys})[:4000])
    path=pathlib.Path(output);path.mkdir(parents=True,exist_ok=False)
    (path/'queries.jsonl').write_text(payload)
    result=dict(cases=len(expected),recorded_heatmaps=sampled,exact=True,stdout_sha256=hashlib.sha256(run.stdout.encode()).hexdigest())
    (path/'verification.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result))

if __name__=='__main__': main()

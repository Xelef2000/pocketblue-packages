"""Generate reproducible scalar and stateful differential cases, no private data."""
import argparse
from collections import Counter
import json
from pathlib import Path
import random
import struct
import subprocess
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'touch-re'))
from pen_acos import acos_bits, bits
from pen_dft_peak import find_peak
from pen_dft_window import power_window
from pen_snr import select_antennas, phase_differences, run_snr
from pen_ring_history import RingHistory

def reference(q):
    op=q['op']
    if op=='acos':return acos_bits(q['word'])
    if op=='peak':return find_peak(q['real'],q['imag'],q['start'],q['end'])
    if op=='power':return power_window(q['real'],q['imag'],q['center'],q['roi'],q['coefficients'])
    def window(w):
        b=bytearray(48);struct.pack_into('<9h9h',b,8,*w['real'],*w['imag']);struct.pack_into('<b',b,46,w['center']);return b
    if op=='select':
        out=bytearray(struct.pack('<18I',*q['output']));valid,count=select_antennas(q['maximum'],window(q),out,q['count']);return valid,count,struct.unpack('<18I',out)
    if op=='phase':return [bits(x) for x in phase_differences(struct.pack('<18I',*q['values']),q['count'])]
    if op=='snr':
        raw=bytearray(0xd90);source=bytearray(18)
        for axis in range(2):
            for i,w in enumerate(q['windows'][axis]):
                at=(0x300 if axis==0 else 0)+48*i;raw[at:at+48]=window(w)
        for bank in range(2):raw[0xd8c+bank*2:0xd8e+bank*2]=bytes(q['selectors'][bank])
        source[8]=q['mode'];source[9]=q['secondary'];struct.pack_into('<I',source,12,q['kind']);source[16:18]=bytes(q['maximum'])
        return struct.unpack('<9I',run_snr(raw,source))
    if op=='history':
        h=RingHistory();states=[]
        for action in q['actions']:
            kind=action[0]
            if kind=='set':h.set_history(*(struct.unpack('<d',struct.pack('<Q',x))[0] for x in action[1:]))
            else:getattr(h,{'get':'get_history','missing':'missing_signal'}.get(kind,kind))()
            states.append([*(struct.unpack('<Q',struct.pack('<d',x))[0] for x in (h.x,h.y)),h.remaining,h.recovery,h.force,h.use_history(),h.force_centroids(),h.during_corruption(),h.valid_history()])
        return states
    raise ValueError('unknown operation')

def cases():
    rng=random.Random(20261110)
    for b in [0,0x80000000,0x7f800000,0xff800000,0x7f800001,0xff800001,0x3f800000,0xbf800000,0x3f000000,0xbf000000,0x32800000]:
        for delta in range(-2,3):yield dict(op='acos',word=(b+delta)&0xffffffff)
    for _ in range(20000):yield dict(op='acos',word=rng.getrandbits(32))
    for _ in range(10000):yield dict(op='acos',word=bits(rng.uniform(-1,1)))
    def w():return dict(real=[rng.randint(-32768,32767) for _ in range(9)],imag=[rng.randint(-32768,32767) for _ in range(9)],center=rng.randint(0,122))
    for _ in range(2000):
        x=w();yield dict(op='peak',**x,start=rng.randrange(10),end=rng.randrange(10))
        center=x['center'];yield dict(op='power',**x,roi=[rng.randint(0,center),rng.randint(center,122)],coefficients=[rng.uniform(0,2),rng.uniform(0,2)])
        if rng.randrange(4)==0:x['real']=[0]*9;x['imag']=[0]*9
        yield dict(op='select',**x,maximum=rng.randrange(124),output=[bits(rng.uniform(-1,1)) for _ in range(18)],count=rng.randrange(4))
        yield dict(op='phase',values=[bits(rng.uniform(-1,1)) for _ in range(18)],count=rng.randrange(4))
    for _ in range(1000):yield dict(op='snr',windows=[[w() for _ in range(16)] for _ in range(2)],selectors=[[rng.randrange(16) for _ in range(2)] for _ in range(2)],maximum=[rng.randrange(124),rng.randrange(124)],mode=rng.randrange(8),secondary=bool(rng.randrange(2)),kind=rng.randrange(8))
    for _ in range(100):
        actions=[['set',struct.unpack('<Q',struct.pack('<d',1.))[0],0],['start']]+[['get']]*42
        for _ in range(500):
            kind=rng.choice(['set','start','get','missing','reset']);actions.append([kind]+([rng.getrandbits(64),rng.getrandbits(64)] if kind=='set' else []))
        yield dict(op='history',actions=actions)
    yield dict(op='power',real=[0]*9,imag=[0]*9,center=-1,roi=[0,4],coefficients=[1,1])
    yield dict(op='phase',values=[0]*18,count=4)

def main():
    p=argparse.ArgumentParser();p.add_argument('binary',type=Path);p.add_argument('output',type=Path);a=p.parse_args();a.output.mkdir(exist_ok=False)
    expected=[];counts=Counter()
    with (a.output/'queries.jsonl').open('w') as f:
        for q in cases():
            counts[q['op']]+=1;f.write(json.dumps(q)+'\n')
            try:expected.append({'ok':reference(q)})
            except (ValueError,IndexError,OverflowError):expected.append({'error':True})
    expected=json.loads(json.dumps(expected))
    with (a.output/'queries.jsonl').open() as inp:result=subprocess.run([str(a.binary.resolve())],stdin=inp,capture_output=True,text=True,check=True)
    (a.output/'results.jsonl').write_text(result.stdout);actual=[json.loads(x) for x in result.stdout.splitlines()]
    assert len(actual)==len(expected)
    for i,(x,y) in enumerate(zip(actual,expected)):
        assert x==y,(i,x,y)
    summary=dict(exact_cases=len(expected),counts=counts)
    (a.output/'verification.json').write_text(json.dumps(summary,indent=2)+'\n');print(summary)
if __name__=='__main__':main()

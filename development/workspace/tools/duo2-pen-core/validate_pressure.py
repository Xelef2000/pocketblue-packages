"""Reproducible pressure arithmetic/state differential tests; no private data."""
import argparse
from collections import Counter
import json
from pathlib import Path
import random
import struct
import subprocess
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'touch-re'))
from pen_pressure import PressureSmoother
from pen_pressure_curve import adjust_pressure
from pen_pressure_index import second_bin, pressure_index
from pen_pressure_combine import combine_pressure

def bits(x): return struct.unpack('<I', struct.pack('<f', x))[0]
def f32(x): return struct.unpack('<f', struct.pack('<I', x))[0]
def reference(q):
    op = q['op']
    if op == 'smooth':
        s = PressureSmoother(f32(q['alpha']), q['threshold'])
        s.previous = q.get('previous', 0)
        return [s.update(*a) for a in q['actions']]
    if op == 'adjust':
        return adjust_pressure(q['pressure'], struct.pack('<I4h', q['mode'], *q['coefficients']), [[f32(x) for x in row] for row in q['inverse']])
    if op == 'second': return second_bin(q['peak'], q['first'], q['last'], q['mask'], q['powers'])
    if op == 'index':
        table = bytearray(120)
        for i, row in enumerate(q['table']):
            for key, offset in [('peak',0),('second',10),('start',20),('mode',110)]: table[i+offset] = row[key]
            struct.pack_into('<4h', table, 30+8*i, *row['coefficients'])
        return pressure_index(q['peak'],q['second'],q['powers'],table)
    if op == 'combine':
        source=bytearray(0x320); result=bytearray(8)
        struct.pack_into('<6i',source,0x2a0,*q['values']);source[0x2c0:0x2c6]=bytes(q['bits'])
        source[0x316]=q['special'];source[0x318]=q['enabled'];struct.pack_into('<i',source,0x2e8,q['category'])
        struct.pack_into('<H',result,0,q['initial'])
        combine_pressure(result,source,struct.unpack('<d',struct.pack('<Q',q['threshold']))[0])
        return struct.unpack_from('<H',result)[0],struct.unpack_from('<I',result,4)[0]
    raise ValueError(op)

def cases():
    rng=random.Random(20261111)
    for i in range(300):
        yield dict(op='smooth',alpha=bits(rng.choice([0,1,0.5,rng.random()])),threshold=rng.choice([0,1,10,65535]),actions=[[rng.choice([0,4096,65535,rng.randrange(65536)]),rng.randrange(4)] for _ in range(300)])
    for i in range(6000):
        yield dict(op='adjust',pressure=rng.choice([0,511,512,32767,32768,65535,rng.randrange(65536)]),mode=rng.randrange(4),coefficients=[rng.randint(-32768,32767) for _ in range(4)],inverse=[[bits(rng.uniform(-1,1)*10**(-3*j)) for j in range(5)] for _ in range(2)])
        powers=[rng.getrandbits(32) for _ in range(rng.choice([0,9,32,256]))]
        yield dict(op='second',peak=rng.randrange(256),first=rng.randrange(256),last=rng.randrange(256),mask=rng.getrandbits(32),powers=powers)
        table=[dict(peak=j,second=(j+1)%10,start=rng.randrange(256),mode=rng.randrange(4),coefficients=[rng.randint(-32768,32767) for _ in range(4)]) for j in range(10)]
        chosen=rng.choice(table)
        yield dict(op='index',peak=chosen['peak'],second=chosen['second'],powers=powers,table=table)
        threshold=rng.choice([-1.,0.,1.,100.,1e18,float('nan'),float('inf')])
        yield dict(op='combine',initial=rng.choice([0,1,255,256,65535,rng.randrange(65536)]),values=[rng.choice([0,1,-1,10,-10,-2147483648,rng.randint(-2147483648,2147483647)]) for _ in range(6)],bits=[rng.randrange(2 if i%2 else 256) for _ in range(6)],special=bool(rng.randrange(2)),enabled=bool(rng.randrange(2)),category=rng.randrange(-1,4),threshold=struct.unpack('<Q',struct.pack('<d',threshold))[0])

def main():
    p=argparse.ArgumentParser();p.add_argument('binary',type=Path);p.add_argument('output',type=Path);p.add_argument('--retained-only',action='store_true');a=p.parse_args();a.output.mkdir(exist_ok=False)
    expected=[];counts=Counter()
    with (a.output/'queries.jsonl').open('w') as f:
        for i,q in enumerate(cases()):
            if a.retained_only:
                if q['op']!='smooth':break
                q['previous']=[1,4096,65535,(i*7919)%65536][i%4]
            counts[q['op']]+=1;f.write(json.dumps(q)+'\n')
            try:expected.append({'ok':reference(q)})
            except (ValueError,IndexError,OverflowError):expected.append({'error':True})
    expected=json.loads(json.dumps(expected))
    with (a.output/'queries.jsonl').open() as inp:r=subprocess.run([str(a.binary.resolve())],stdin=inp,capture_output=True,text=True,check=True)
    (a.output/'results.jsonl').write_text(r.stdout);actual=[json.loads(x) for x in r.stdout.splitlines()]
    assert len(actual)==len(expected)
    for i,(x,y) in enumerate(zip(actual,expected)):assert x==y,(i,x,y)
    summary=dict(exact_cases=len(expected),counts=counts)
    (a.output/'verification.json').write_text(json.dumps(summary,indent=2)+'\n');print(summary)
if __name__=='__main__':main()

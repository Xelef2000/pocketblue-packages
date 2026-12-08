"""Differential edge conversion and coarse/fine position combination."""
import argparse,json,random,struct,subprocess,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'touch-re'))
from pen_edge_position import select_edge_mapping,edge_position
from pen_position_combine import combine_position

def word(x):return struct.unpack('<Q',struct.pack('<d',x))[0]
def cases():
    rng=random.Random(20261114)
    for low in (False,True):
        for high in (False,True):
            for antenna in range(256):
                for bounds in ([0,255],[42,60],[60,42]):
                    a=[low,high,antenna,bounds]
                    try:
                        v=select_edge_mapping(*a);r=dict(ok=None if v is None else [v[0],word(v[1])])
                    except ValueError:r=dict(error=True)
                    yield dict(op='mapping',args=a),r
    for n in range(10000):
        antenna=rng.randrange(256);direction=rng.choice([-1.,1.]);ratio=rng.choice([-0.,0.,1e6,-1e6,rng.uniform(-2,2)]);coeff=[rng.uniform(-2,2) for _ in range(2)]
        if n%17==0:coeff=[0.,.6]
        if n%19==0:ratio=float('nan')
        try:r=dict(ok=word(edge_position(antenna,direction,ratio,coeff)))
        except ValueError:r=dict(error=True)
        yield dict(op='edge',args=[antenna,word(direction),word(ratio),list(map(word,coeff))]),r
    for n in range(20000):
        a=[rng.choice([0,1,2,3,4,5,0xffffffff]),*[[rng.choice([-0.,0.,rng.uniform(-1e6,1e6)]) for _ in range(2)] for _ in range(4)],rng.randrange(256),[rng.choice([0,1,2,255]) for _ in range(2)],rng.choice([0,1,2,255]),[[rng.choice([True,False]),rng.choice([None,0,1,2,3,255])] for _ in range(2)]]
        if n%29==0:a[1][0]=1e6+1
        try:r=dict(ok=[list(map(word,xy)) for xy in combine_position(*a)])
        except ValueError:r=dict(error=True)
        q=list(a)
        for i in range(1,5):q[i]=list(map(word,a[i]))
        yield dict(op='combine',args=q),r

def main():
    p=argparse.ArgumentParser();p.add_argument('binary',type=Path);p.add_argument('output',type=Path);a=p.parse_args();a.output.mkdir(exist_ok=False);expected=[];counts={}
    with (a.output/'queries.jsonl').open('w') as f:
        for q,r in cases():f.write(json.dumps(q)+'\n');expected.append(r);counts[q['op']]=counts.get(q['op'],0)+1
    with (a.output/'queries.jsonl').open() as f,(a.output/'results.jsonl').open('w') as out:subprocess.run([str(a.binary.resolve())],stdin=f,stdout=out,check=True)
    actual=[json.loads(line) for line in (a.output/'results.jsonl').read_text().splitlines()];assert len(actual)==len(expected)
    for i,(x,y) in enumerate(zip(actual,expected)):
        if x!=y:
            (a.output/'mismatch.json').write_text(json.dumps(dict(case=i,actual=x,expected=y),indent=2));raise AssertionError(i)
    summary=dict(exact_cases=len(expected),operations=counts);(a.output/'verification.json').write_text(json.dumps(summary,indent=2)+'\n');print(summary)
if __name__=='__main__':main()

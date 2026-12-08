"""Retained offset and jitter differential with threshold/reset/wrap boundaries."""
import argparse,json,random,struct,subprocess,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'touch-re'))
from pen_position_correction import OffsetCorrection,JitterRestrictor

def word(x):return struct.unpack('<I',struct.pack('<f',x))[0]
def cases():
    rng=random.Random(20261113)
    for n in range(250):
        alpha=rng.choice([0,1,.1,.5,rng.random()]);s=OffsetCorrection(alpha);actions=[];expected=[]
        for j in range(200):
            a=[[rng.randrange(-1000,1001) for _ in range(2)],[rng.randrange(-1000,1001) for _ in range(2)],rng.randrange(6),rng.randrange(8)!=0,rng.choice([True,False]),rng.randrange(8)==0,rng.randrange(2)]
            if j%17==0:a[1]=[1<<20,-(1<<20)]
            if j==199:a[2]=6
            actions.append(a)
            try:result=dict(ok=list(s.update(*a[:3],enabled=a[3],hold=a[4],flag_b8=a[5],field_b0=a[6])))
            except ValueError:result=dict(error=True)
            expected.append(dict(state=[list(map(word,s.offset)),s.valid,s.pending_reset],result=result))
        yield dict(op='offset',alpha=word(alpha),state=[[0,0],False,False],actions=actions),dict(ok=expected)
    for n in range(250):
        thresholds=[rng.choice([0,1,2,100,10000,0xffffffff]) for _ in range(4)];limit=rng.choice([0,1,5,20,0xfffffffe]);s=JitterRestrictor(thresholds,limit)
        if n%3==0:s.count=limit
        initial=[list(s.anchor),list(s.candidate),s.count,s.active];actions=[];expected=[]
        for j in range(200):
            xy=[rng.randrange(-5,6) for _ in range(2)]
            if j%19==0:xy=[65536,0]
            if j%41==0:xy=[1<<20,-(1<<20)]
            a=[xy,2,2,rng.randrange(4),rng.choice([0,1,255])]
            if j%13==0:a[1:3]=[rng.randrange(6),rng.randrange(6)]
            if j==199:a[3]=4
            actions.append(a)
            try:
                xy,remaining=s.update(*a);result=dict(ok=[list(xy),remaining])
            except ValueError:result=dict(error=True)
            expected.append(dict(state=[list(s.anchor),list(s.candidate),s.count,s.active],result=result))
        yield dict(op='jitter',thresholds=thresholds,limit=limit,state=initial,actions=actions),dict(ok=expected)

def main():
    p=argparse.ArgumentParser();p.add_argument('binary',type=Path);p.add_argument('output',type=Path);a=p.parse_args();a.output.mkdir(exist_ok=False);expected=[]
    with (a.output/'queries.jsonl').open('w') as f:
        for q,r in cases():f.write(json.dumps(q)+'\n');expected.append(r)
    with (a.output/'queries.jsonl').open() as f,(a.output/'results.jsonl').open('w') as out:subprocess.run([str(a.binary.resolve())],stdin=f,stdout=out,check=True)
    actual=[json.loads(line) for line in (a.output/'results.jsonl').read_text().splitlines()];assert len(actual)==len(expected)
    for i,(x,y) in enumerate(zip(actual,expected)):
        if x!=y:
            (a.output/'mismatch.json').write_text(json.dumps(dict(case=i,actual=x,expected=y),indent=2));raise AssertionError(i)
    summary=dict(exact_sequences=len(expected),exact_actions=sum(len(x['ok']) for x in expected));(a.output/'verification.json').write_text(json.dumps(summary,indent=2)+'\n');print(summary)
if __name__=='__main__':main()

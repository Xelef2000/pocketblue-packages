"""Retained finite Kalman differential against the pinned Python arithmetic."""
import argparse,json,random,struct,subprocess,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'touch-re'))
from pen_position_kalman import PositionKalman

def word(x):return struct.unpack('<Q',struct.pack('<d',x))[0]
def snapshot(s):return [None if s.state is None else list(map(word,s.state)),[list(map(word,row)) for row in s.covariance],word(s.measurement),word(s.speed),list(map(word,s.previous_xy)),s.previous_counter]
def cases():
    rng=random.Random(20261112)
    for n in range(200):
        s=PositionKalman();actions=[];expected=[];counter=rng.randrange(256)
        for j in range(200):
            if j%31:counter=(counter+rng.choice([1,2,5,128,255]))%256
            xy=[rng.uniform(-10000,10000) for _ in range(2)] if n%2 else [rng.randrange(-10000,10001) for _ in range(2)]
            a=[xy,counter,rng.choice([0,.1,.5,1,2,1e6,rng.random()])]
            if j==199:a[2]=-1
            actions.append([list(map(word,xy)),counter,word(a[2])])
            try:
                xy,speed=s.update(*a);result=dict(ok=[list(map(word,xy)),None if speed is None else word(speed)])
            except ValueError:result=dict(error=True)
            expected.append(dict(state=snapshot(s),result=result))
        yield dict(actions=actions),dict(ok=expected)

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

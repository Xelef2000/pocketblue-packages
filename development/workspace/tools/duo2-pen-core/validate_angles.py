"""Differential retained angles, missing samples, report math and clock branches."""
import argparse,json,random,struct,subprocess,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'touch-re'))
from pen_angle_smoothing import AngleSmoother
from pen_angle_interpolation import fill_angle_gaps,interpolate_angle
from pen_interpolation import interpolate
from pen_interpolation_state import InterpolationState

def word(x):return struct.unpack('<Q',struct.pack('<d',x))[0]
def snap(s):return [s.remaining,word(s.previous_unwrapped),s.previous_output,list(map(word,s.history))]
def cases():
    rng=random.Random(20261115)
    for n in range(200):
        s=AngleSmoother();initial=snap(s);actions=[];expected=[]
        for j in range(300):
            v=65535 if 90<=j%200<180 else rng.choice([0,1,35999,20000,20001,rng.randrange(36000)])
            a=[v,2 if j%71 else rng.randrange(6),rng.choice([0,1,100,20000,65535])]
            if j==299:a[0]=36000
            actions.append(a)
            try:r=dict(ok=s.update(*a))
            except ValueError:r=dict(error=True)
            expected.append(dict(state=snap(s),result=r))
        yield dict(op='smooth',state=initial,actions=actions),dict(ok=expected)
    for n in range(10000):
        h=[rng.choice([0,35999,36000,65535,rng.randrange(65536)]) for _ in range(4)];v=rng.choice([0,35999,36000,65535,rng.randrange(65536)]);mode=rng.choice([0,1,2,3,0xffffffff])
        yield dict(op='gaps',history=h,value=v),dict(ok=list(fill_angle_gaps(h,v)))
        output,history=interpolate_angle(h,v,mode)
        yield dict(op='angle',history=h,value=v,mode=mode),dict(ok=[output,list(history)])
    for n in range(20000):
        points=[[rng.randrange(-(1<<20),(1<<20)+1),rng.randrange(-(1<<20),(1<<20)+1),rng.choice([0.,-0.,1.,rng.random()])] for _ in range(3)];c=[rng.randrange(256) for _ in range(4)]
        if n%13==0:c[1]=c[0]
        if n%17==0:points[0][2]=1.1
        try:
            x,y,p=interpolate(*points,c);r=dict(ok=[[x,y],word(p)])
        except ValueError:r=dict(error=True)
        yield dict(op='report',args=[*[[p[:2],word(p[2])] for p in points],c]),r
    for n in range(20000):
        state=[rng.randrange(4),rng.randrange(3),rng.choice([-10,0,100,2**63-1,-2**63])];s=InterpolationState(*state)
        a=[rng.choice([True,False]),[rng.choice([-1,0,32767,-32768]) for _ in range(2)],rng.randrange(8),rng.randrange(8),rng.randrange(8),rng.randrange(3),rng.randrange(5),rng.choice([True,False])]
        times=[rng.choice([0,1_999_999_999,2_000_000_000,2_000_000_001,2**63-1,-2**63]) for _ in range(2)];calls=[]
        def clock():calls.append(times[len(calls)]);return calls[-1]
        try:r=dict(ok=s.update(valid=a[0],pair=a[1],category=a[2],report_state=a[3],prior_category=a[4],noisy_mode=a[5],report_mode=a[6],hold=a[7],clock=clock))
        except ValueError:r=dict(error=True)
        yield dict(op='mode',state=state,args=a,times=times),dict(ok=dict(state=[s.mode,s.previous_mode,s.timestamp_ns],clock_calls=len(calls),result=r))
        if calls:
            yield dict(op='mode',state=state,args=a,times=[]),dict(ok=dict(need_clock=1))
            if len(calls)==2:yield dict(op='mode',state=state,args=a,times=times[:1]),dict(ok=dict(need_clock=2))

def main():
    p=argparse.ArgumentParser();p.add_argument('binary',type=Path);p.add_argument('output',type=Path);a=p.parse_args();a.output.mkdir(exist_ok=False);expected=[];counts={}
    with (a.output/'queries.jsonl').open('w') as f:
        for q,r in cases():f.write(json.dumps(q)+'\n');expected.append(r);counts[q['op']]=counts.get(q['op'],0)+len(q.get('actions',[0]))
    with (a.output/'queries.jsonl').open() as f,(a.output/'results.jsonl').open('w') as out:subprocess.run([str(a.binary.resolve())],stdin=f,stdout=out,check=True)
    actual=[json.loads(line) for line in (a.output/'results.jsonl').read_text().splitlines()];assert len(actual)==len(expected)
    for i,(x,y) in enumerate(zip(actual,expected)):
        if x!=y:
            (a.output/'mismatch.json').write_text(json.dumps(dict(case=i,actual=x,expected=y),indent=2));raise AssertionError(i)
    summary=dict(exact_queries=len(expected),actions=counts);(a.output/'verification.json').write_text(json.dumps(summary,indent=2)+'\n');print(summary)
if __name__=='__main__':main()

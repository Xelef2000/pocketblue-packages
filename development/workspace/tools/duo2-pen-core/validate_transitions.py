"""Deterministic differential checks of transition state and wrapped geometry."""
import argparse,json,random,struct,subprocess,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'touch-re'))
from pen_triangle_correction import triangle_correction
from pen_triangle_state import TriangleState
from pen_interpolation_correction import InterpolationCorrection

def word(x):return struct.unpack('<Q',struct.pack('<d',x))[0]
def snapshot(s):
    if isinstance(s,TriangleState):return [s.methods,s.candidates,s.delta,s.active]
    return [s.retained,s.previous,s.previous_xy,s.methods]
def cases():
    rng=random.Random(20261115)
    def pair():return tuple(rng.choice([rng.randint(-300,300),0,5,6,299,300,46341,-2**31,2**31-1]) for _ in range(2))
    def weight():return rng.choice([0.,-0.,.001,.5,1.,100.,-1.,101.,float('nan'),float('inf'),rng.uniform(0,2)])
    def methods():return tuple(rng.choice([3,6,7,10,rng.randrange(12)]) for _ in range(2))
    for _ in range(20000):
        args=[pair(),pair(),pair(),weight(),rng.choice([True,False])]
        try:r=dict(ok=triangle_correction(*args))
        except ValueError:r=dict(error=True)
        args[3]=word(args[3]);yield dict(op='leaf',args=args),r,1
    for op in ('triangle','retained'):
        for _ in range(400):
            s=TriangleState(methods(),tuple(pair() for _ in range(10)),pair(),rng.randrange(256)) if op=='triangle' else InterpolationCorrection(pair(),pair(),pair(),methods())
            state=snapshot(s);actions=[];out=[]
            for _ in range(100):
                if op=='triangle':
                    a=dict(enabled=rng.choice([True,True,False]),methods=methods(),candidates=tuple(pair() for _ in range(10)),statistics=[rng.choice([0,1,2**32-1]) for _ in range(4)])
                    select=rng.randrange(3)==0
                    if not select:a.update(xy=pair(),report_state=rng.choice([0,7,8]),previous_xy=pair(),current_xy=pair(),weight=weight())
                    try:r=dict(ok=s.select(**a) if select else s.update(**a))
                    except ValueError:r=dict(error=True)
                    if 'weight' in a:a['weight']=word(a['weight'])
                    a['select']=select
                else:
                    a=dict(category=rng.randrange(5),report_state=rng.choice([0,7,8]),valid=rng.choice([0,1,255]),hold=rng.randrange(256),xy=pair(),correction=pair(),methods=methods(),mode=rng.randrange(4),previous_mode=rng.randrange(4),prior_category=rng.randrange(5),weight=weight())
                    try:r=dict(ok=s.update(**a))
                    except ValueError:r=dict(error=True)
                    a['weight']=word(a['weight'])
                actions.append(a);out.append(dict(state=snapshot(s),result=r))
            yield dict(op=op,state=state,actions=actions),dict(ok=out),len(actions)

def main():
    p=argparse.ArgumentParser();p.add_argument('binary',type=Path);p.add_argument('output',type=Path);a=p.parse_args();a.output.mkdir(exist_ok=False);expected=[];counts={}
    with (a.output/'queries.jsonl').open('w') as f:
        for q,r,n in cases():f.write(json.dumps(q)+'\n');expected.append(json.loads(json.dumps(r)));counts[q['op']]=counts.get(q['op'],0)+n
    with (a.output/'queries.jsonl').open() as f,(a.output/'results.jsonl').open('w') as out:subprocess.run([str(a.binary.resolve())],stdin=f,stdout=out,check=True)
    actual=[json.loads(line) for line in (a.output/'results.jsonl').read_text().splitlines()];assert len(actual)==len(expected)
    for i,(x,y) in enumerate(zip(actual,expected)):
        if x!=y:
            (a.output/'mismatch.json').write_text(json.dumps(dict(case=i,actual=x,expected=y),indent=2));raise AssertionError(i)
    summary=dict(exact_queries=len(expected),actions=counts);(a.output/'verification.json').write_text(json.dumps(summary,indent=2)+'\n');print(summary)
if __name__=='__main__':main()

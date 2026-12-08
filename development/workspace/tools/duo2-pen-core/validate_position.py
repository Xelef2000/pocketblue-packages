"""Differential retained position stages, branch boundaries and filter blending."""
import argparse,json,random,struct,subprocess,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'touch-re'))
from pen_position_alpha import AlphaConfig,PositionAlpha
from pen_position_iir import IIRConfig,PositionIIR
from pen_filter_selector import FilterSelector

def bits(v):return struct.unpack('<I',struct.pack('<f',v))[0]
def bits64(v):return struct.unpack('<Q',struct.pack('<d',v))[0]
def ast(s):return [s.counter,s.guard_active,list(map(bits,s.delta))]
def cases():
    rng=random.Random(20261111)
    for n in range(150):
        config=[n%3!=0,rng.random(),rng.random()];s=PositionAlpha(AlphaConfig(*config));actions=[];out=[]
        for j in range(150):
            # Repeated large displacements activate the guard; quiet samples expire it.
            p=[0,0];c=[601,601] if j%40<10 else [rng.randrange(-650,651),0]
            if j%19==0:p=[-(1<<20),1<<20];c=[1<<20,-(1<<20)]
            a=[p,c,2 if j%13 else 1,rng.choice([.001,100,1e6]),rng.random(),j%11==0,j%17==0]
            if j==149:a[3]=0
            actions.append(a)
            try:r=dict(ok=list(map(bits,s.update(*a[:5],flag_b4=a[5],flag_b5=a[6]))))
            except ValueError:r=dict(error=True)
            out.append(dict(state=ast(s),result=r))
        yield dict(op='alpha',config=config,state=[0,False,[0,0]],actions=actions),dict(ok=out)
    for n in range(150):
        cfg=[[n%3!=0,rng.random(),rng.random()],[[rng.random(),rng.choice([.001,100,1e6])] for _ in range(4)],rng.random(),rng.random(),rng.random(),rng.choice([0,1,10,255]),rng.random()]
        s=PositionIIR(IIRConfig(AlphaConfig(*cfg[0]),*cfg[1:]));actions=[];out=[]
        for j in range(150):
            a=[[rng.randrange(-1000,1001) for _ in range(2)],[rng.randrange(-1000,1001) for _ in range(2)],rng.randrange(6),rng.randrange(6),rng.randrange(4),rng.randrange(3),[rng.randrange(6) for _ in range(2)],[rng.choice([0,100,100.000001,100.00001,101]) for _ in range(2)],rng.randrange(3),[rng.choice([False,True]) for _ in range(4)],rng.choice([None,.1,.9]),rng.choice([None,.2,.8])]
            if j%3:a[3]=a[2]
            if j==149:a[10]=1.1
            actions.append(a)
            try:r=dict(ok=list(map(bits,s.update(*a[:4],category=a[4],previous_mode=a[5],regions=tuple(a[6]),speeds=a[7],report_mode=a[8],flag_b4=a[9][0],flag_b5=a[9][1],flag_b9=a[9][2],flag_ba=a[9][3],normal_override=a[10],edge_override=a[11]))))
            except ValueError:r=dict(error=True)
            out.append(dict(state=[ast(s.alpha),list(s.previous_regions),s.transition_remaining],result=r))
        yield dict(op='iir',config=cfg,state=[[0,False,[0,0]],[0,0],0],actions=actions),dict(ok=out)
    for n in range(150):
        s=FilterSelector();actions=[];out=[];blends=[]
        for j in range(150):
            a=[rng.randrange(6),rng.randrange(6),[rng.randrange(6) for _ in range(2)],[rng.choice([100,100.000001,100.00001,101]) for _ in range(2)],rng.randrange(3)]
            events=[];iir=[rng.uniform(-1e6,1e6) for _ in range(2)];kalman=[rng.uniform(-1e6,1e6) for _ in range(2)]
            def call(name,v=None):events.append(name);return v
            result=s.update(*a,iir=lambda:call('iir',iir),kalman=lambda:call('kalman',kalman),initialize_kalman=lambda:call('init'))
            plan=['init' in events,'iir' in events,'kalman' in events,s.mode,s.remaining+1 if 'iir' in events and 'kalman' in events else 0]
            assert events==(['init'] if plan[0] else [])+(['iir'] if plan[1] else [])+(['kalman'] if plan[2] else [])
            actions.append(a);out.append(dict(state=[s.mode,s.remaining],result=dict(ok=plan)))
            blends.append((dict(op='blend',plan=plan,iir=list(map(bits64,iir)),kalman=list(map(bits64,kalman))),dict(ok=list(map(bits64,result)))))
        yield dict(op='selector',state=[0,0],actions=actions),dict(ok=out)
        yield from blends

def main():
    p=argparse.ArgumentParser();p.add_argument('binary',type=Path);p.add_argument('output',type=Path);a=p.parse_args();a.output.mkdir(exist_ok=False)
    expected=[];counts={}
    with (a.output/'queries.jsonl').open('w') as f:
        for q,r in cases():
            f.write(json.dumps(q)+'\n');expected.append(r);counts[q['op']]=counts.get(q['op'],0)+len(q.get('actions',[0]))
    with (a.output/'queries.jsonl').open() as f, (a.output/'results.jsonl').open('w') as out:
        subprocess.run([str(a.binary.resolve())],stdin=f,stdout=out,check=True)
    actual=[json.loads(x) for x in (a.output/'results.jsonl').read_text().splitlines()];assert len(actual)==len(expected)
    for i,(x,y) in enumerate(zip(actual,expected)):
        if x!=y:
            (a.output/'mismatch.json').write_text(json.dumps(dict(case=i,actual=x,expected=y),indent=2));raise AssertionError(i)
    summary=dict(exact_cases=len(expected),actions=counts);(a.output/'verification.json').write_text(json.dumps(summary,indent=2)+'\n');print(summary)
if __name__=='__main__':main()

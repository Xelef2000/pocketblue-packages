"""Stateful pressure interpolation/exit comparison, including aliased reports."""
import argparse,json,random,subprocess,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'touch-re'))
from pen_pressure_interpolation import PressureReport,PressureInterpolation
from pen_pressure_exit import exit_pressure

def reference(q):
    s=PressureInterpolation(*q['state']);reports=[PressureReport(*r) for r in q['reports']];ids={id(r):i for i,r in enumerate(reports)};out=[]
    for a in q['actions']:
        result=None
        if a[0]=='sample':s.sample(reports[a[1]],threshold=a[2],force=a[3])
        elif a[0]=='update':s.update(reports[a[1]],[reports[i] for i in a[2]],prior_category=a[3],missing_count=a[4],threshold=a[5])
        else:
            pending,actions,count=exit_pressure(s,[reports[i] for i in a[1]],missing_count=a[2],bounds=a[3]);result=[[ids[id(r)] for r in pending],[[kind=='emit',ids[id(r)]] for kind,r in actions],count]
        out.append(dict(state=[s.current,s.target,s.step,s.awaiting,s.recovery],reports=[[r.pressure,r.flags,r.category,list(r.xy),r.window] for r in reports],result=result))
    return out

def cases():
    rng=random.Random(20261111)
    for _ in range(400):
        state=[rng.randrange(65536),rng.randrange(65536),rng.randint(-32768,32767),rng.randrange(2),rng.randrange(2)]
        reports=[[rng.randrange(65536),rng.randrange(256),rng.randrange(4),[rng.randint(-11000,11000) for _ in range(2)],rng.randrange(4)] for _ in range(10)]
        actions=[]
        for _ in range(100):
            kind=rng.choice(['sample','update','exit']);history=rng.sample(range(10),rng.randrange(11))
            if kind=='sample':a=[kind,rng.randrange(10),rng.randrange(65536),bool(rng.randrange(2))]
            elif kind=='update':a=[kind,rng.randrange(10),history,rng.randrange(4),rng.randrange(256),rng.randrange(65536)]
            else:a=[kind,history,rng.randrange(256),[-10000,10000,-10000,10000]]
            actions.append(a)
        yield dict(state=state,reports=reports,actions=actions)
def main():
    p=argparse.ArgumentParser();p.add_argument('binary',type=Path);p.add_argument('output',type=Path);a=p.parse_args();a.output.mkdir(exist_ok=False);expected=[];count=0
    with (a.output/'queries.jsonl').open('w') as f:
        for q in cases():f.write(json.dumps(q)+'\n');expected.append(dict(ok=reference(q)));count+=len(q['actions'])
    with (a.output/'queries.jsonl').open() as f:r=subprocess.run([str(a.binary.resolve())],stdin=f,capture_output=True,text=True,check=True)
    (a.output/'results.jsonl').write_text(r.stdout);actual=[json.loads(x) for x in r.stdout.splitlines()];assert len(actual)==len(expected)
    for i,(x,y) in enumerate(zip(actual,expected)):assert x==y,i
    summary=dict(exact_sequences=len(expected),exact_actions=count);(a.output/'verification.json').write_text(json.dumps(summary,indent=2)+'\n');print(summary)
if __name__=='__main__':main()

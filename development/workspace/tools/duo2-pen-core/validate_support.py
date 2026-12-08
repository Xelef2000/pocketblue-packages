"""Differential suspension, antenna topology and border-history state checks."""
import argparse,json,random,struct,subprocess,sys
from pathlib import Path
from types import SimpleNamespace
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'touch-re'))
import pen_border_history as h
from pen_border import antenna_near_border
from pen_suspension import SuspensionManager

def cases():
 r=random.Random(20261120)
 def raw(n):return bytearray(r.randbytes(n))
 for _ in range(20000):
  q=dict(op='antenna',axis=r.randrange(3),antenna=r.randrange(256),margin=r.randrange(256),regions=[list(raw(4)) for _ in range(r.randrange(1,6))],stitched=r.randrange(3),lookup=[r.choice([0,1,2,3,4,255]) for _ in range(r.randrange(257))],flip=list(raw(2)),swap=r.randrange(2))
  try:v=antenna_near_border(q['axis'],q['antenna'],q['margin'],q['regions'],q['stitched'],q['lookup'],q['flip'],q['swap']);expected=dict(ok=list(v))
  except ValueError:expected=dict(error=True)
  yield q,expected
 for _ in range(20000):
  reports=[SimpleNamespace(window=r.randrange(4),category=r.randrange(6)) for _ in range(r.randrange(1,25))];cut=r.randrange(len(reports)+1);pending=list(range(cut));incoming=list(range(cut,len(reports))) if r.randrange(5) else []
  q=dict(op='suspension',reports=[[v.window,v.category] for v in reports],pending=pending,incoming=incoming);s=SuspensionManager([reports[i] for i in pending]);out,first=s.update([reports[i] for i in incoming]);ids={id(v):i for i,v in enumerate(reports)}
  yield q,dict(ok=dict(reports=[[v.window,v.category] for v in reports],pending=[ids[id(v)] for v in s.pending],result=dict(ok=[[ids[id(v)] for v in out],None if first is None else ids[id(first)]])))
 for _ in range(300):
  data=raw(0x30);initial=data.hex();out=[];actions=[]
  for _ in range(100):
   op=r.choice(['reset','update','history','position','trigger','handle']);a=dict(op=op);result=None
   if op=='reset':defaults=raw(8);a['defaults']=defaults.hex();h.reset(data,defaults)
   elif op=='update':values=raw(32);a['values']=values.hex();h.update(data,values)
   elif op=='history':a['kind']=r.randrange(5);result=h.history(data,a['kind']).hex()
   else:
    aux=raw(0xe78);output=raw(0x128);kind=r.randrange(5);defaults=raw(8);source=raw(0x408)
    for offset in (0xe44,0xe48,0xe4c,0xe50,0xe70):struct.pack_into('<I',aux,offset,r.randrange(11))
    struct.pack_into('<2i',output,0x6c,r.randrange(6),r.randrange(6));source[0x2b0]=r.randrange(4)
    if op=='position':a.update(auxiliary=aux.hex(),kind=kind,defaults=defaults.hex());h.new_position(data,aux,kind,defaults)
    elif op=='trigger':a.update(source=source.hex(),output=output.hex(),criterion=r.randrange(3),ring=r.randrange(4),enabled=r.randrange(4));result=h.trigger(data,source,output,a['criterion'],a['ring'],a['enabled'])
    else:
     scenario=raw(8);categories=[r.randrange(2**32) for _ in range(3)];a.update(output=output.hex(),auxiliary=aux.hex(),scenario=scenario.hex(),kind=kind,categories=categories)
     try:h.handle(output,aux,scenario,kind,categories);error=False
     except ValueError:error=True
     result=dict(output=output.hex(),auxiliary=aux.hex(),scenario=scenario.hex(),error=error)
   actions.append(a);out.append(dict(data=data.hex(),result=result))
  yield dict(op='history',data=initial,actions=actions),dict(ok=out)

def main():
 p=argparse.ArgumentParser();p.add_argument('binary',type=Path);p.add_argument('output',type=Path);a=p.parse_args();a.output.mkdir(exist_ok=False);expected=[]
 with (a.output/'queries.jsonl').open('w') as f:
  for q,r in cases():f.write(json.dumps(q)+'\n');expected.append(r)
 with (a.output/'queries.jsonl').open() as f,(a.output/'results.jsonl').open('w') as out:subprocess.run([str(a.binary.resolve())],stdin=f,stdout=out,check=True)
 actual=[json.loads(line) for line in (a.output/'results.jsonl').read_text().splitlines()];assert len(actual)==len(expected)
 for i,(x,y) in enumerate(zip(actual,expected)):
  if x!=y:
   (a.output/'mismatch.json').write_text(json.dumps(dict(case=i,actual=x,expected=y),indent=2));raise AssertionError(i)
 summary=dict(exact_queries=len(expected),checks=70000);(a.output/'verification.json').write_text(json.dumps(summary,indent=2)+'\n');print(summary)
if __name__=='__main__':main()

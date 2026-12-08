"""Tip-offset retained filtering and the reference's approximate trigonometry."""
import argparse,json,random,struct,subprocess,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'touch-re'))
from pen_tip_offset import TipOffset
from pen_trig import cosine,bearing

def word(v):return struct.unpack('<Q',struct.pack('<d',v))[0]
def single(v):return struct.unpack('<I',struct.pack('<f',v))[0]
def cases():
 r=random.Random(20261124)
 for _ in range(20000):
  angle=r.uniform(-101,101)
  try:result=dict(ok=single(cosine(angle)))
  except ValueError:result=dict(error=True)
  yield dict(op='cosine',angle=word(angle)),result
 for _ in range(20000):
  x,y=[r.choice([0.,-0.,r.uniform(-1e10,1e10)]) for _ in range(2)]
  yield dict(op='bearing',x=word(x),y=word(y)),dict(ok=single(bearing(x,y)))
 for _ in range(300):
  s=TipOffset();actions=[];out=[];counter=0
  for _ in range(200):
   counter=(counter+r.choice([0,1,1,1,2,3,100]))&0xffffffff
   a=dict(previous=[r.uniform(-1,1) for _ in range(2)],current=[r.uniform(-1,1) for _ in range(2)],tilt=r.randrange(9001),azimuth=r.randrange(36001),counter=counter,valid=bool(r.randrange(2)),coefficients=[r.uniform(-.1,.1) for _ in range(3)]+[r.uniform(-.0001,.0001) for _ in range(2)],tilt_threshold=r.randrange(9001),angle_alpha=r.random(),tilt_alpha=r.random(),scale=[r.uniform(100,10000) for _ in range(2)])
   try:result=dict(ok=list(s.update(**a)))
   except ValueError:result=dict(error=True)
   q=dict(a);q['threshold']=word(q.pop('tilt_threshold'))
   for k in ('previous','current','coefficients','scale'):q[k]=list(map(word,q[k]))
   for k in ('angle_alpha','tilt_alpha'):q[k]=word(q[k])
   actions.append(q);out.append(dict(history=list(map(word,s.history)),counter=s.previous_counter,entry=s.entry_field,result=result))
  yield dict(op='tip',history=[word(65535.)]*5,counter=0,entry=50,actions=actions),dict(ok=out)

def main():
 p=argparse.ArgumentParser();p.add_argument('binary',type=Path);p.add_argument('output',type=Path);a=p.parse_args();a.output.mkdir(exist_ok=False);expected=[]
 with (a.output/'queries.jsonl').open('w') as f:
  for q,r in cases():f.write(json.dumps(q)+'\n');expected.append(r)
 with (a.output/'queries.jsonl').open() as f,(a.output/'results.jsonl').open('w') as out:subprocess.run([str(a.binary.resolve())],stdin=f,stdout=out,check=True)
 actual=[json.loads(line) for line in (a.output/'results.jsonl').read_text().splitlines()];assert len(actual)==len(expected)
 for i,(x,y) in enumerate(zip(actual,expected)):
  if x!=y:
   (a.output/'mismatch.json').write_text(json.dumps(dict(case=i,actual=x,expected=y),indent=2));raise AssertionError(i)
 summary=dict(exact_queries=len(expected),checks=100000);(a.output/'verification.json').write_text(json.dumps(summary,indent=2)+'\n');print(summary)
if __name__=='__main__':main()

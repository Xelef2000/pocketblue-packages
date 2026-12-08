"""Retained zero-force distance, sigmoid and contact hysteresis checks."""
import argparse,json,random,struct,subprocess,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'touch-re'))
from pen_z_distance import ZDistance,MAX_FLOAT

def word(v):return struct.unpack('<I',struct.pack('<f',v))[0]
def double(v):return struct.unpack('<Q',struct.pack('<d',v))[0]
def cases():
 r=random.Random(20261122)
 for _ in range(200):
  data=bytearray(0x1f0);cfg=struct.pack('<6f',10,20,5,15,r.uniform(5,25),r.uniform(1,4));decay=r.uniform(.5,.99);gain=1-decay;s=ZDistance(data,cfg,decay,gain);s.reset_pen();s.reset();initial=bytes(s.data);actions=[];out=[]
  for i in range(500):
   op=r.choice(['handle']*20+['counters','inking','uplink','add']+(['reset','pen'] if i%150==0 else []));stats=bytearray(0x46);value=struct.unpack('<f',struct.pack('<f',r.choice([r.uniform(-30,50),MAX_FLOAT]) if op not in ('add','counters') else r.uniform(-30,50)))[0];a=dict(op=op,stats=stats.hex(),value=word(value),valid=bool(r.randrange(2)),physical=bool(r.randrange(2)),mode=r.randrange(6))
   try:
    if op=='reset':s.reset()
    elif op=='pen':s.reset_pen()
    elif op=='handle':s.handle(a['valid'],value,a['mode'],a['physical'],stats)
    elif op=='counters':s.counters(value,stats)
    elif op=='uplink':s.uplink()
    else:getattr(s,op)(value)
    error=False
   except (ValueError,OverflowError,ZeroDivisionError):error=True
   actions.append(a);out.append(dict(data=s.data.hex(),stats=stats.hex(),average=None if s.average_update is None else word(s.average_update),error=error))
  yield dict(data=initial.hex(),config=cfg.hex(),decay=double(decay),gain=double(gain),actions=actions),dict(ok=out)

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

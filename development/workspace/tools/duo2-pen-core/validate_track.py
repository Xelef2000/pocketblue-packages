"""Compare track state, allocation behavior and report bytes after every action."""
import argparse,json,random,struct,subprocess,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'touch-re'))
from pen_track_manager import TrackManager,validity

def cases():
 r=random.Random(20261116)
 def raw(n):return bytearray(r.randbytes(n))
 def source():
  s=raw(0xb8)
  for off in (0x74,0x78,0x84,0x88,0xb4):struct.pack_into('<I',s,off,r.randrange(12))
  for off in (0x54,0x58,0x64,0x68):struct.pack_into('<i',s,off,r.choice([r.randint(-1000,1000),-2**31,2**31-1]))
  for off in (0x70,0xa0,0xa1,0xa3,0xa4,0xa8,0xb0):s[off]=r.choice([0,1,2,3,5,7,8,255])
  return s
 for _ in range(500):
  data=raw(0x48);config=raw(0x30)
  struct.pack_into('<I',data,0x24,r.randrange(6))
  for off in (0x3c,0x40):struct.pack_into('<f',data,off,r.uniform(-100,100))
  struct.pack_into('<f',config,0x2c,r.uniform(0,4))
  s=TrackManager(data,config);initial=bytes(data);actions=[];out=[]
  for _ in range(150):
   op=r.choice(['reset','validity','position','transition','rate','update','update','update']);a=dict(op=op)
   if op=='reset':result=s.reset()
   elif op=='validity':src=source();a['source']=src.hex();result=validity(src)
   elif op=='position':a['xy']=[r.randint(-1000,1000) for _ in range(2)];result=s.valid_position(*a['xy'])
   elif op=='transition':src=source();a.update(source=src.hex(),signal=r.randrange(5));result=s.transition(src,a['signal'])
   elif op=='rate':report=raw(0xc8);struct.pack_into('<I',report,0xa0,r.choice([0,6,7,8,11]));a['report']=report.hex();s.rate(report);result=report.hex()
   else:
    src=source();current=raw(0xc8);alloc=None if r.randrange(5)==0 else raw(0xc8);a.update(source=src.hex(),current=current.hex(),allocation=None if alloc is None else alloc.hex());calls=[]
    def allocate():calls.append(1);return alloc
    status,state,report=s.update(src,current,allocate)
    result=dict(status=status,state=state,report=None if report is None else report.hex(),current=current.hex(),allocation_calls=len(calls))
   actions.append(a);out.append(dict(data=s.data.hex(),result=result))
  yield dict(data=initial.hex(),config=config.hex(),actions=actions),dict(ok=out)

def main():
 p=argparse.ArgumentParser();p.add_argument('binary',type=Path);p.add_argument('output',type=Path);a=p.parse_args();a.output.mkdir(exist_ok=False);expected=[]
 with (a.output/'queries.jsonl').open('w') as f:
  for q,r in cases():f.write(json.dumps(q)+'\n');expected.append(r)
 with (a.output/'queries.jsonl').open() as f,(a.output/'results.jsonl').open('w') as out:subprocess.run([str(a.binary.resolve())],stdin=f,stdout=out,check=True)
 actual=[json.loads(line) for line in (a.output/'results.jsonl').read_text().splitlines()];assert len(actual)==len(expected)
 for i,(x,y) in enumerate(zip(actual,expected)):
  if x!=y:
   (a.output/'mismatch.json').write_text(json.dumps(dict(case=i,actual=x,expected=y),indent=2));raise AssertionError(i)
 summary=dict(exact_queries=len(expected),actions=sum(len(x['ok']) for x in expected));(a.output/'verification.json').write_text(json.dumps(summary,indent=2)+'\n');print(summary)
if __name__=='__main__':main()

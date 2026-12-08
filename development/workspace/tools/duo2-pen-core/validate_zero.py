"""Integrated distance/contact pressure reconstruction with retained histories."""
import argparse,json,random,struct,subprocess,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'touch-re'))
from pen_zero_force_post import ZeroForcePost

def word(v):return struct.unpack('<I',struct.pack('<f',v))[0]
def double(v):return struct.unpack('<Q',struct.pack('<d',v))[0]
def cases():
 r=random.Random(20261123)
 for seq in range(200):
  data=bytearray(0x2f8);cfg=bytearray(0x30);cfg[0x28]=r.randrange(2);struct.pack_into('<I',cfg,0x2c,r.randrange(4));distance=struct.pack('<6f',10,20,5,15,r.uniform(5,25),r.uniform(1,4));decay=r.uniform(.5,.99);gain=1-decay;factor=r.uniform(.1,1.5);curve=(seq%3,[1,0,0,1]);coeff=[[1.,0.,0.,0.,0.]]*2
  struct.pack_into('<3f',data,0xe8,1.,.1,10.);struct.pack_into('<f',data,0x6c,.95);s=ZeroForcePost(data,cfg,distance,struct.pack('<I4h',curve[0],*curve[1]),coeff,[[],[],[]],decay,gain,factor);s.distance.reset_pen();s.distance.reset();s.data[0x100:0x2f0]=s.distance.data;initial=s.data.hex();actions=[];out=[]
  for i in range(500):
   source=bytearray(0x28);source[0]=r.randrange(2);struct.pack_into('<f',source,4,r.uniform(-30,50));source[8]=r.randrange(2);struct.pack_into('<f',source,12,r.uniform(1,5));struct.pack_into('<IH',source,0x18,r.randrange(3),r.choice([0,65535,r.randrange(4097)]));source[0x1e]=r.choice([0,1,2,3,4,5]);struct.pack_into('<H',source,0x20,r.choice([65535,r.randrange(18000)]));struct.pack_into('<I',source,0x24,i)
   actions.append(source.hex())
   try:result=dict(ok=s.update(source).hex())
   except (ValueError,ZeroDivisionError,OverflowError):result=dict(error=True)
   out.append(dict(data=s.data.hex(),distance=s.distance.data.hex(),entries=s.entries.data.hex(),histories=[list(h) for h in s.histories],voltage=None if s.voltage_update is None else word(s.voltage_update),average=None if s.distance.average_update is None else word(s.distance.average_update),result=result))
  yield dict(data=initial,config=cfg.hex(),distance_config=distance.hex(),curve=curve,coefficients=[[word(v) for v in row] for row in coeff],histories=[[],[],[]],decay=double(decay),gain=double(gain),exit_factor=double(factor),actions=actions),dict(ok=out)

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

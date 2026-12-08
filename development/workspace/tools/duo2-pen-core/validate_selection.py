"""Edge selection and amplitude correction reference comparisons."""
import argparse,json,random,struct,subprocess,sys,dataclasses
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'touch-re'))
from pen_edge_samples import select_samples
from pen_edge_gate import should_refresh
from pen_model_area import model_area,near_edge_model
from pen_amplitude_criteria import amplitude_criteria

def cases():
 r=random.Random(20261128)
 for i in range(10000):
  a,l,u,t,g=[r.randrange(256) for _ in range(5)]
  result=dataclasses.asdict(select_samples(a,l,u,t,g));result=json.loads(json.dumps(result))
  yield dict(op='samples',antenna=a,lower=l,upper=u,tip=t,ring=g),dict(ok=result)
  l,u=sorted([l,u]);method=r.choice([0,1,6,7,8,2**32-1])
  yield dict(op='refresh',antenna=a,lower=l,upper=u,method=method),dict(ok=should_refresh(a,l,u,method))
  regions=[sorted([r.randrange(256),r.randrange(256)])+sorted([r.randrange(256),r.randrange(256)]) for _ in range(r.randrange(1,5))];lookup=[r.choice([255,*range(len(regions))]) for _ in range(r.randrange(257))];stitched=r.randrange(2);flip=[r.randrange(2) for _ in range(2)];swap=r.randrange(2);current=[r.randrange(256) for _ in range(2)];reference=[r.randrange(256) for _ in range(2)]
  q=dict(regions=regions,lookup=lookup,stitched=stitched,flip=flip,swap=swap,current=current,reference=reference)
  yield dict(op='area',**q),dict(ok=model_area(current,reference,regions,stitched,lookup))
  yield dict(op='edge',**q),dict(ok=list(near_edge_model(current,reference,regions,stitched,lookup,flip,swap)))
  data=bytearray(r.randbytes(0xd70));mode=r.randrange(256);vendor=r.randrange(256);struct.pack_into('<I',data,0xf0,mode);index=mode*6+vendor*2;profile=r.randbytes(0x106+index);config=bytearray(r.randbytes(0x972+index));config[0x4e1]=r.randrange(2);axis=r.randrange(2);bins=[r.randrange(9) for _ in range(4)];flags=[r.randrange(256) for _ in range(4)];stitched=r.randrange(256)
  if i%13==0:data[0x168:0x240]=bytes(0xd8)
  q=dict(op='amplitude',data=data.hex(),profile=list(profile),config=list(config),axis=axis,bins=bins,flags=flags,vendor=vendor,stitched=stitched)
  result=amplitude_criteria(data,profile,config,axis,bins,flags,vendor,stitched)
  yield q,dict(ok=dict(result=result,data=data.hex()))

def main():
 p=argparse.ArgumentParser();p.add_argument('binary',type=Path);p.add_argument('output',type=Path);a=p.parse_args();a.output.mkdir(exist_ok=False)
 proc=subprocess.Popen([str(a.binary.resolve()),'--stream'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True);n=0
 with (a.output/'queries.jsonl').open('w') as queries,(a.output/'results.jsonl').open('w') as results:
  for q,expected in cases():
   line=json.dumps(q)+'\n';queries.write(line);proc.stdin.write(line);proc.stdin.flush();line=proc.stdout.readline();results.write(line);actual=json.loads(line)
   if actual!=expected:
    (a.output/'mismatch.json').write_text(json.dumps(dict(case=n,query=q,actual=actual,expected=expected)));raise AssertionError(n)
   n+=1
 proc.stdin.close();assert proc.wait()==0
 result=dict(exact_queries=n);(a.output/'verification.json').write_text(json.dumps(result,indent=2)+'\n');print(result)
if __name__=='__main__':main()

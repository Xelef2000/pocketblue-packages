"""Stateful Hasta symbol aggregation, parity, identity and button comparisons."""
import argparse,json,random,struct,subprocess,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'touch-re'))
from pen_hasta_digital import HastaDigital

def cases():
 from pen_blackprint import BlackPrint
 r=random.Random(20261205)
 for i in range(30000):
  data=bytearray(r.randbytes(0x20));cfg=bytearray(r.randbytes(0x200));cfg[0xcc]=r.randrange(10);cfg[0xcd]=r.randrange(4);roi=sorted([r.randrange(64),r.randrange(64)])+sorted([r.randrange(64),r.randrange(64)]);peaks=[r.choice([roi[a*2],roi[a*2+1],r.randrange(128)]) for a in range(2)];second=[r.randrange(256) for _ in range(2)];thresholds=[r.randrange(2**32) for _ in range(2)];signals=[[r.randrange(2**32) for _ in range(256)] for _ in range(2)];powers=[r.randrange(2**32) for _ in range(2)];dfts=bytearray(r.randbytes(0x600));source=bytearray(r.randbytes(0x2d0));source[0x30]=r.randrange(8);source[0x31]=r.randrange(2);source[0x32]=r.randrange(2);source[0x64]=r.randrange(3);source[0x2c8]=r.randrange(17);output=bytearray(r.randbytes(2))
  for mode in range(8):
   for off in (8,12):struct.pack_into('<f',cfg,mode*0x38+off,r.uniform(0,20))
  struct.pack_into('<2f',data,0x10,r.uniform(0,1),r.uniform(1,10))
  for base in range(0,0x600,0x30):
   dfts[base+0x2c]=r.randrange(32);dfts[base+0x2d]=r.randrange(32,64);dfts[base+0x2e]=r.choice(roi)
  q=dict(data=data.hex(),config=cfg.hex(),roi=roi,peaks=peaks,second=second,thresholds=thresholds,signals=signals,powers=powers,dfts=dfts.hex(),source=source.hex(),output=output.hex());state=BlackPrint(data,cfg,roi,thresholds,signals,peaks,second,powers,dfts);error=None
  try:state.update(source,output)
  except ValueError as e:error=str(e)
  yield q,dict(ok=dict(data=state.data.hex(),output=output.hex(),error=error))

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

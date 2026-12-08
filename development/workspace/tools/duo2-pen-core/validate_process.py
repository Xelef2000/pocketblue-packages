"""Process setup/reset snapshots, stitching bounds and retained-byte checks."""
import argparse,json,random,struct,subprocess,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'touch-re'))
from pen_process_init import initialize
from pen_process_helpers import hover_height,prepare_magnitudes
from pen_process_reset import reset_processing

def cases():
 r=random.Random(20261130)
 for i in range(5000):
  left,right,high,low=[r.randrange(2**32) for _ in range(4)];mode=r.randrange(8)
  yield dict(op='height',left=left,right=right,high=high,low=low,mode=mode),dict(ok=hover_height(left,right,mode,high,low))
  source=bytearray(r.randbytes(0x12e9));source[0x18]=mode;output=r.randbytes(0x1c);result=bytearray(r.randbytes(0x68));modes=r.randbytes(r.randrange(9));address=r.randrange(2**48)
  q=dict(op='magnitudes',source=source.hex(),output=output.hex(),result=result.hex(),modes=list(modes),address=address);error=None
  try:prepare_magnitudes(source,output,result,address,modes)
  except ValueError as e:error=str(e)
  yield q,dict(ok=dict(result=result.hex(),error=error))
  data=bytearray(r.randbytes(0x1568));source=bytearray(r.randbytes(0x12f0));source[0x18]=mode;output=bytearray(r.randbytes(0x180));cfg=bytearray(r.randbytes(0x70));struct.pack_into('<I',data,0x1550,r.randrange(4));struct.pack_into('<2H',cfg,0x6c,*[r.choice([0,r.randrange(100),5000]) for _ in range(2)]);enabled=[r.randrange(2) for _ in range(2)];tables=[list(r.randbytes(256)) for _ in range(2)];counts=[r.randrange(257) for _ in range(2)];regions=[list(r.randbytes(c)) for c in counts];address=r.randrange(2**48)
  q=dict(op='initialize',data=data.hex(),source=source.hex(),output=output.hex(),cfg=cfg.hex(),enabled=enabled,tables=tables,counts=counts,regions=regions,address=address);error=None
  try:initialize(data,source,output,cfg,enabled,tables,counts,regions,address)
  except ValueError as e:error=str(e)
  yield q,dict(ok=dict(data=data.hex(),source=source.hex(),output=output.hex(),error=error))
  data=bytearray(r.randbytes(0x169a));output=bytearray(r.randbytes(0x180));border=r.randbytes(8);q=dict(op='reset',data=data.hex(),output=output.hex(),border=list(border));reset_processing(data,output,border)
  yield q,dict(ok=dict(data=data.hex(),output=output.hex(),error=None))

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

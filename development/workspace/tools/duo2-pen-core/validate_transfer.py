"""Solver snapshot round trips, including masked axes and preserved byte ranges."""
import argparse,json,random,subprocess,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'touch-re'))
from pen_ls_transfer import create_aux,store_aux

def cases():
 r=random.Random(20261129)
 for seq in range(1000):
  obj=bytearray(r.randbytes(0xd68));aux=bytearray(r.randbytes(0xe78));output=bytearray(r.randbytes(0x128));raw=bytearray(r.randbytes(0x600));source=bytes(0x408)
  q=dict(obj=obj.hex(),aux=aux.hex(),output=output.hex(),raw=raw.hex(),actions=[]);expected=[]
  for i in range(10):
   if r.randrange(2):
    coords=r.randbytes(0x50);centers=r.randbytes(2);alternate=r.randbytes(2);force=r.randrange(256)
    q['actions'].append(dict(op='create',coordinates=coords.hex(),centers=list(centers),alternate=list(alternate),force=force));create_aux(obj,coords,aux,source,output,centers,alternate,force,raw)
   else:
    enabled=[r.randrange(2) for _ in range(2)];q['actions'].append(dict(op='store',enabled=enabled));store_aux(obj,aux,source,output,enabled,raw)
   expected.append(dict(obj=obj.hex(),aux=aux.hex(),output=output.hex(),raw=raw.hex()))
  yield q,dict(ok=expected)

def main():
 p=argparse.ArgumentParser();p.add_argument('binary',type=Path);p.add_argument('output',type=Path);a=p.parse_args();a.output.mkdir(exist_ok=False)
 proc=subprocess.Popen([str(a.binary.resolve()),'--stream'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True);n=0
 with (a.output/'queries.jsonl').open('w') as queries,(a.output/'results.jsonl').open('w') as results:
  for q,expected in cases():
   line=json.dumps(q)+'\n';queries.write(line);proc.stdin.write(line);proc.stdin.flush();line=proc.stdout.readline();results.write(line);actual=json.loads(line)
   if actual!=expected:
    (a.output/'mismatch.json').write_text(json.dumps(dict(case=n,actual=actual,expected=expected)));raise AssertionError(n)
   n+=len(q['actions'])
 proc.stdin.close();assert proc.wait()==0
 result=dict(exact_actions=n);(a.output/'verification.json').write_text(json.dumps(result,indent=2)+'\n');print(result)
if __name__=='__main__':main()

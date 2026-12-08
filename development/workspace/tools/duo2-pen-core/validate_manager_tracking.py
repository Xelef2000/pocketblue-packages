"""Stateful Hasta symbol aggregation, parity, identity and button comparisons."""
import argparse,json,random,struct,subprocess,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'touch-re'))
from pen_hasta_digital import HastaDigital

def cases():
 import types
 sys.modules.setdefault('unicorn',types.SimpleNamespace(UC_HOOK_CODE=0,arm64_const=types.SimpleNamespace()))
 from reference_pen_manager_tracking_hook import run_manager_tracking
 r=random.Random(20261211)
 class Runtime:
  def __init__(self,manager,source):self.manager=manager;self.source=source;self.uc=self
  def buf(self,p):
   if 0x100000<=p<0x103510:return self.manager,p-0x100000
   if 0x200000<=p<0x200020:return self.source,p-0x200000
   raise ValueError('unexpected tracking test address')
  def read(self,p,fmt):b,o=self.buf(p);return struct.unpack_from(fmt,b,o)
  def write(self,p,fmt,*v):b,o=self.buf(p);struct.pack_into(fmt,b,o,*v)
  def mem_read(self,p,n):b,o=self.buf(p);return bytes(b[o:o+n])
  def mem_write(self,p,v):b,o=self.buf(p);b[o:o+len(v)]=v
 for i in range(15000):
  manager=bytearray(r.randbytes(0x3510));source=bytearray(r.randbytes(32));source[1]=r.choice([0,1,3,9,25,255]);struct.pack_into('<i',manager,0x128,r.choice([-2**31,-1,0,1,2,10,2**31-1]));struct.pack_into('<I',manager,0x13c,r.randrange(5));enabled=bool(r.randrange(2));q=dict(op='tracking',manager=manager.hex(),source=source.hex(),enabled=enabled);run_manager_tracking(Runtime(manager,source),0x36560c,[0x100000,0x200000,int(enabled)]);yield q,dict(ok=manager.hex())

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

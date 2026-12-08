"""Stateful Hasta symbol aggregation, parity, identity and button comparisons."""
import argparse,json,random,struct,subprocess,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'touch-re'))
from pen_hasta_digital import HastaDigital

def cases():
 import types,math
 sys.modules.setdefault('unicorn',types.SimpleNamespace(UC_HOOK_CODE=0,arm64_const=types.SimpleNamespace()))
 from reference_pen_manager_report_hook import prepare_report
 r=random.Random(20261208)
 class Runtime:
  def __init__(self,source,output,constants):self.source=source;self.output=output;self.constants=constants;self.uc=self
  def buf(self,p):
   if 0x200000<=p<0x200014:return self.source,p-0x200000
   if 0x300000<=p<0x300020:return self.output,p-0x300000
   raise ValueError('unexpected test memory address')
  def read(self,p,fmt):
   if p in self.constants:return self.constants[p]
   b,o=self.buf(p);return struct.unpack_from(fmt,b,o)
  def write(self,p,fmt,*v):
   if p==0xd2a140:self.constants[p]=v;return
   b,o=self.buf(p);struct.pack_into(fmt,b,o,*v)
  def mem_read(self,p,n):b,o=self.buf(p);return bytes(b[o:o+n])
  def mem_write(self,p,v):b,o=self.buf(p);b[o:o+len(v)]=v
 for i in range(30000):
  source=bytearray(r.randbytes(20));output=bytearray(r.randbytes(32));previous=r.choice([0,65535,2**31,2**32-1,r.randrange(65536)]);timestamp=r.randrange(65536);transform=r.randrange(3);axis=r.randrange(3);flip=[r.randrange(2) for _ in range(2)];swap=r.randrange(2);dimensions=[r.randrange(2**32) for _ in range(2)];pi=math.pi
  if i%7==0:struct.pack_into('<H',source,14,65535)
  if i%11==0:struct.pack_into('<H',source,16,65535)
  q=dict(source=source.hex(),output=output.hex(),previous=previous,timestamp=timestamp,transform=transform,axis_order=axis,flip=flip,swap=swap,dimensions=dimensions,pi=struct.unpack('<Q',struct.pack('<d',pi))[0]);constants={0xd2a140:(previous,),0xa0eb0:(pi,),0xc2df90:(0x400000,),0x400000:(0x500000,),0x500048:(axis,),0x1001c0:(0x600000,),0x1001c8:(0x600001,),0x1001d0:(0x600002,),0x600000:(flip[0],),0x600001:(flip[1],),0x600002:(swap,),0x100150:(dimensions[0],),0x100154:(dimensions[1],)};runtime=Runtime(source,output,constants);prepare_report(runtime,0x100000,0x200000,0x300000,timestamp,transform)
  yield q,dict(ok=dict(source=source.hex(),output=output.hex(),previous=constants[0xd2a140][0],error=None))

def main():
 p=argparse.ArgumentParser();p.add_argument('binary',type=Path);p.add_argument('output',type=Path);p.add_argument('--models',type=Path);a=p.parse_args();a.output.mkdir(exist_ok=False)
 proc=subprocess.Popen([str(a.binary.resolve()),'--stream',*(['--models',str(a.models.resolve())] if a.models else [])],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True);n=0
 with (a.output/'queries.jsonl').open('w') as queries,(a.output/'results.jsonl').open('w') as results:
  for q,expected in cases():
   line=json.dumps(q)+'\n';queries.write(line);proc.stdin.write(line);proc.stdin.flush();line=proc.stdout.readline();results.write(line);actual=json.loads(line)
   if actual!=expected:
    (a.output/'mismatch.json').write_text(json.dumps(dict(case=n,query=q,actual=actual,expected=expected)));raise AssertionError(n)
   n+=1
 proc.stdin.close();assert proc.wait()==0
 result=dict(exact_queries=n);(a.output/'verification.json').write_text(json.dumps(result,indent=2)+'\n');print(result)
if __name__=='__main__':main()

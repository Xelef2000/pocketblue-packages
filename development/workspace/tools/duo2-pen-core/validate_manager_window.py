"""Stateful Hasta symbol aggregation, parity, identity and button comparisons."""
import argparse,json,random,struct,subprocess,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'touch-re'))
from pen_hasta_digital import HastaDigital

def cases():
 import types
 sys.modules.setdefault('unicorn',types.SimpleNamespace(UC_HOOK_CODE=0,arm64_const=types.SimpleNamespace()))
 from reference_pen_manager_prepare_hook import run_manager_prepare
 r=random.Random(20261210)
 class Runtime:
  def __init__(self,regions,constants):self.regions=regions;self.constants=constants;self.uc=self
  def buf(self,p):
   for base,data in self.regions:
    if base<=p<base+len(data):return data,p-base
   raise ValueError('unexpected window test address')
  def read(self,p,fmt):
   if p in self.constants:return self.constants[p]
   data,o=self.buf(p);return struct.unpack_from(fmt,data,o)
  def write(self,p,fmt,*v):
   if p==0x400011:self.constants[p]=v;return
   data,o=self.buf(p);struct.pack_into(fmt,data,o,*v)
  def mem_read(self,p,n):data,o=self.buf(p);return bytes(data[o:o+n])
  def mem_write(self,p,v):data,o=self.buf(p);data[o:o+len(v)]=v
 for i in range(10000):
  manager=bytearray(r.randbytes(0x3510));feedback=bytearray(r.randbytes(0x350));source=bytearray(r.randbytes(0x1352));table=bytearray(r.randbytes(49*8));initialized=bool(r.randrange(2));vendor=r.randrange(256);unsigned=r.randrange(3);relative=r.randrange(65536);mode=r.randrange(19);struct.pack_into('<I',source,0x30,mode);struct.pack_into('<f',source,0x134c,r.choice([0.,-0.,float('inf'),float('-inf'),float('nan'),r.uniform(-1e6,1e6)]));struct.pack_into('<Q',manager,0x34f8,0x700000);q=dict(manager=manager.hex(),feedback=feedback.hex(),source=source.hex(),table=[list(table[j:j+8]) for j in range(0,len(table),8)],initialized=initialized,vendor=vendor,unsigned=unsigned,relative=relative,feedback_address=0x600000)
  constants={0xc2df90:(0x400000,),0xc2df88:(0x400010,),0x400010:(1,),0x400000:(0x500000,),0x500cd0:(unsigned,),0xc2e410:(0x800000,),0x800000+mode*2:(relative,),0xc2e080:(0x600000,),0xc2e078:(0x400011,),0x400011:(int(initialized),),0x700144:(vendor,)}
  runtime=Runtime([(0x100000,manager),(0x200000,source),(0x600000,feedback),(0x2a3798,table)],constants);error=None
  try:run_manager_prepare(runtime,0x361554,[0x100000,0x200000])
  except ValueError as e:error=str(e)
  yield q,dict(ok=dict(manager=manager.hex(),feedback=feedback.hex(),source=source.hex(),initialized=bool(constants[0x400011][0]),error=error))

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

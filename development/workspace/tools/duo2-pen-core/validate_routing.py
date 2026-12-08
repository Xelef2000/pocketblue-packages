"""Stateful Hasta symbol aggregation, parity, identity and button comparisons."""
import argparse,json,random,struct,subprocess,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'touch-re'))
from pen_hasta_digital import HastaDigital

def cases():
 import types
 sys.modules.setdefault('unicorn',types.SimpleNamespace(UC_HOOK_CODE=0,arm64_const=types.SimpleNamespace()))
 from reference_pen_manager_prepare_hook import run_manager_prepare
 r=random.Random(20261209)
 class Runtime:
  def __init__(self,output,constants):self.output=output;self.constants=constants
  def read(self,p,fmt):
   if 0x300000<=p<0x300020:return struct.unpack_from(fmt,self.output,p-0x300000)
   return self.constants[p]
  def write(self,p,fmt,*v):
   if 0x300000<=p<0x300020:struct.pack_into(fmt,self.output,p-0x300000,*v)
   else:self.constants[p]=v
 for i in range(20000):
  output=bytearray(r.randbytes(32));enabled=bool(r.randrange(2));gap,width,left=[r.randrange(2**32) for _ in range(3)];fold=r.randrange(256);relative=bool(r.randrange(2))
  q=dict(op='route',output=output.hex(),enabled=enabled,gap=gap,width=width,left=left,fold=fold,relative=relative)
  constants={0xc2df90:(0x400000,),0xc2df88:(0x400010,),0x400010:(1,),0x400000:(0x500000,),0x500038:(3 if enabled else 2,),0xc2dfd0:(0x600000,),0xc2dfc8:(0x400011,),0x400011:(r.randrange(2),),0x600030:(gap,),0x500068:(width,),0x600004:(left,),0x500863:(int(relative),),0x600020:(fold,)}
  runtime=Runtime(output,constants);run_manager_prepare(runtime,0x3652d4,[0x100000,0x300000]);region=constants.get(0x100144,(None,))[0]
  yield q,dict(ok=dict(output=output.hex(),region=region))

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

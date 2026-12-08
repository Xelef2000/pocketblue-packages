"""Stateful Hasta symbol aggregation, parity, identity and button comparisons."""
import argparse,json,random,struct,subprocess,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'touch-re'))
from pen_hasta_digital import HastaDigital

def cases():
 import types
 sys.modules.setdefault('unicorn',types.SimpleNamespace(UC_HOOK_CODE=0,arm64_const=types.SimpleNamespace()))
 from reference_pen_manager_identity_hook import run_identity
 r=random.Random(20261207)
 class Runtime:
  def __init__(self,manager,history):self.manager=manager;self.history=history
  def buf(self,p):
   if 0x100000<=p<0x103510:return self.manager,p-0x100000
   if 0x200000<=p<0x200170:return self.history,p-0x200000
   raise ValueError('test address outside snapshots')
  def read(self,p,fmt):b,o=self.buf(p);return struct.unpack_from(fmt,b,o)
  def write(self,p,fmt,*v):b,o=self.buf(p);struct.pack_into(fmt,b,o,*v)
 for seq in range(300):
  manager=bytearray(r.randbytes(0x3510));history=bytearray(r.randbytes(0x170));struct.pack_into('<Q',manager,0x34f8,0x200000);manager[0]=r.randrange(11);manager[0x47c]=r.choice([255,r.randrange(8)]);history[0x46]=r.randrange(10);history[0x47]=r.randrange(10);ids=[r.randrange(2**32) for _ in range(8)]
  for i in range(8):struct.pack_into('<I',history,0x49+i*29,ids[i]);history[0x5c+i*29]=r.choice([255,r.randrange(8)]);history[0x65+i*29]=r.randrange(2)
  runtime=Runtime(manager,history);q=dict(manager=manager.hex(),history=history.hex(),actions=[]);expected=[]
  for i in range(40):
   op=r.choice(['cycle','local','reset','lookup','filter','update','finalize']);value=r.choice([0,2**32-1,*ids]);a=dict(op=op,value=value,pending=bool(r.randrange(2)));base=0x200000
   if op in ('local','lookup'):a['value']=value&255
   value=a['value'];address={'cycle':0x687964,'local':0x6876a0,'reset':0x69c2d4,'lookup':0x69c134,'filter':0x69c2e4,'update':0x367218,'finalize':0x361d64}[op]
   if op in ('reset','lookup','filter'):base+=0x2c
   elif op in ('update','finalize'):base=0x100000
   error=None;result=None
   try:result=run_identity(runtime,address,[base,value,int(a['pending'])])
   except ValueError as e:error=str(e)
   q['actions'].append(a);expected.append(dict(manager=manager.hex(),history=history.hex(),result=result,error=error))
  yield q,dict(ok=expected)

def main():
 p=argparse.ArgumentParser();p.add_argument('binary',type=Path);p.add_argument('output',type=Path);a=p.parse_args();a.output.mkdir(exist_ok=False)
 proc=subprocess.Popen([str(a.binary.resolve()),'--stream'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True);n=0
 with (a.output/'queries.jsonl').open('w') as queries,(a.output/'results.jsonl').open('w') as results:
  for q,expected in cases():
   line=json.dumps(q)+'\n';queries.write(line);proc.stdin.write(line);proc.stdin.flush();line=proc.stdout.readline();results.write(line);actual=json.loads(line)
   if actual!=expected:
    (a.output/'mismatch.json').write_text(json.dumps(dict(case=n,query=q,actual=actual,expected=expected)));raise AssertionError(n)
   n+=len(q['actions'])
 proc.stdin.close();assert proc.wait()==0
 result=dict(exact_actions=n);(a.output/'verification.json').write_text(json.dumps(result,indent=2)+'\n');print(result)
if __name__=='__main__':main()

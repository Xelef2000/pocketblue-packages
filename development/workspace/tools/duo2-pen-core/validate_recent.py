"""Stateful Hasta symbol aggregation, parity, identity and button comparisons."""
import argparse,json,random,struct,subprocess,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'touch-re'))
from pen_hasta_digital import HastaDigital

def cases():
 import types
 sys.modules.setdefault('unicorn',types.SimpleNamespace(UC_HOOK_CODE=0,arm64_const=types.SimpleNamespace()))
 from reference_pen_recent_history_hook import run_recent
 r=random.Random(20261212)
 class Runtime:
  def __init__(self,data,table,initialized,allowed,now,random):
   self.data=data;self.table=table;self.guard=bytearray([int(initialized)]);self.scratch=bytearray(8);self.events=[];self.uc=self;self.callbacks={'time':lambda _:self.time(now)}
   if allowed:self.callbacks.update(rand=lambda:self.random(random),srand=self.seed)
  def time(self,v):self.events.append(dict(kind='time',value=v));return v
  def random(self,v):self.events.append(dict(kind='random',value=v));return v
  def seed(self,v):self.events.append(dict(kind='seed',seed=v))
  def buf(self,p):
   for base,data in [(0x100000,self.data),(0x2a3798,self.table),(0x300000,self.guard),(0x400000,self.scratch)]:
    if base<=p<base+len(data):return data,p-base
   raise ValueError('unexpected recent test address')
  def read(self,p,fmt):
   if p==0xc2e988:return (0x300000,)
   b,o=self.buf(p);return struct.unpack_from(fmt,b,o)
  def write(self,p,fmt,*v):b,o=self.buf(p);struct.pack_into(fmt,b,o,*v)
  def mem_write(self,p,v):b,o=self.buf(p);b[o:o+len(v)]=v
 for i in range(20000):
  data=bytearray(r.randbytes(0x11c));table=bytearray(r.randbytes(49*8));data[0x1a]=r.randrange(10);data[0x1b]=r.randrange(10);data[0x1c]=r.randrange(10);data[0x116]=r.randrange(2);data[0x108]=r.choice([255,r.randrange(8)]);now=r.randrange(-2**40,2**40);ids=[r.randrange(2**32) for _ in range(8)]
  for j,identity in enumerate(ids):
   struct.pack_into('<I',data,0x1d+j*29,identity);data[0x2f+j*29]=r.randrange(9);data[0x30+j*29]=r.choice([255,r.randrange(8)]);data[0x39+j*29]=r.randrange(2);struct.pack_into('<q',data,0x31+j*29,now+r.randrange(-3000000,3000000))
  struct.pack_into('<I',data,0,r.choice([0,*ids]));initialized=bool(r.randrange(2));allowed=bool(r.randrange(4));random_value=r.randrange(-2**31,2**31);runtime=Runtime(data,table,initialized,allowed,now,random_value);op=r.choice(['vendor','kind','assign','update']);action=dict(op=op,identity=r.choice([0,r.randrange(2**32),*ids]),protocol=r.choice([0,4]),enable=bool(r.randrange(2)),vendor=r.randrange(256),kind=r.randrange(65536));q=dict(data=data.hex(),table=[list(table[j:j+8]) for j in range(0,len(table),8)],initialized=initialized,random_allowed=allowed,action=action);error=None;result=None
  args={'vendor':[action['identity'],0x400000,0x400004],'kind':[0x100000,action['vendor'],action['kind']],'assign':[0x100000,int(action['enable'])],'update':[0x100000,action['identity'],action['protocol']]}[op]
  try:
   run_recent(runtime,{'vendor':0x64b42c,'kind':0x69b534,'assign':0x69b400,'update':0x69b190}[op],args)
   if op=='vendor':result=[struct.unpack_from('<H',runtime.scratch)[0],runtime.scratch[4]]
  except ValueError as e:error=str(e)
  q['events']=runtime.events;yield q,dict(ok=dict(data=data.hex(),initialized=bool(runtime.guard[0]),events_used=len(runtime.events),result=result,error=error))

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

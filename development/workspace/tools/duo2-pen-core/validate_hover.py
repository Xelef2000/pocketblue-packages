"""Stateful threshold validation across reset, boundary and hysteresis transitions."""
import argparse,json,random,struct,subprocess,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'touch-re'))
from pen_highfreq_hover import highfreq_hover

def cases():
 r=random.Random(20261127)
 def put(b,o,fmt,v):struct.pack_into(fmt,b,o,v)
 for seq in range(200):
  data=bytearray(r.randbytes(0xd68));config=bytearray(0x4c0);profile=struct.pack('<II',r.randrange(400000),r.randrange(400000));database=bytearray(r.randbytes(0x94c))
  for off,v in [(0x4b4,r.uniform(0,1)),(0x4b8,r.uniform(1,2)),(0x4bc,r.uniform(0,1))]:put(config,off,'<f',v)
  for vendor in range(256):put(database,0x148+vendor*8,'<f',r.uniform(.1,3))
  put(data,0x100,'<f',r.uniform(0,1e6));put(data,0xfc,'<I',r.randrange(11));put(data,0xe0,'<I',r.randrange(2));data[0xd4:0xd8]=bytes([0,63,0,63])
  q=dict(data=data.hex(),config=config.hex(),profile=profile.hex(),database=list(database),actions=[]);expected=[];time=r.randrange(2**32);vendor=r.randrange(256);identity=r.randrange(2**32)
  for i in range(150):
   time=(time+r.choice([0,1000000,600000001]))&0xffffffff
   if i%11==0:vendor=r.randrange(256)
   if i%23==0:identity=r.randrange(2**32)
   source=bytearray(0x408);put(source,0x2a8,'<I',time);put(source,0x2ac,'<I',identity if i%7 else 0);source[0x2b0]=r.choice([0,1,2,2,2,3]);source[0x2b7]=vendor;source[0x2b8]=r.choice([1,2,2,2]);source[0x2b9]=r.randrange(2);source[0x3f8]=r.randrange(4)
   for off in (0x41,0x42,0x45,0x46):source[off]=r.randrange(2)
   peaks=[r.choice([0,63,r.randrange(64)]) for _ in range(2)]
   q['actions'].append(dict(source=source.hex(),peaks=peaks))
   highfreq_hover(data,source,profile,config,database,peaks)
   expected.append(dict(data=data.hex(),database=list(database),error=None))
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
 result=dict(exact_updates=n);(a.output/'verification.json').write_text(json.dumps(result,indent=2)+'\n');print(result)
if __name__=='__main__':main()

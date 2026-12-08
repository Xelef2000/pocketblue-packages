"""Stateful Hasta symbol aggregation, parity, identity and button comparisons."""
import argparse,json,random,struct,subprocess,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'touch-re'))
from pen_hasta_digital import HastaDigital

def cases():
 r=random.Random(20261201)
 for seq in range(300):
  data=bytearray(r.randbytes(0xd0));data[0x28:0x5c]=bytes(r.randrange(2) for _ in range(0x34));data[0x9c:0xa7]=bytes(r.randrange(2) for _ in range(11));data[0xa7]=r.randrange(2);data[0xa8]=r.randrange(6);data[0xb0]=r.randrange(6);data[0xb1]=r.randrange(4);struct.pack_into('<I',data,0xb8,r.randrange(3));data[0xbc]=r.randrange(2);thresholds=[r.randrange(2**32) for _ in range(2)];state=HastaDigital(data,thresholds);q=dict(data=data.hex(),thresholds=thresholds,actions=[]);expected=[];cycle=r.randrange(2**32)
  for i in range(200):
   output=r.randbytes(24)
   if i%19==0:
    a=dict(op='none',output=output.hex());output=state.no_detection(output)
   else:
    count=r.choice([0,2,4,6,8,8,8]);bits=[r.randrange(2) for _ in range(count)];powers=[r.choice([-2**31,2**31-1,0,r.randrange(-100000,100000)]) for _ in range(count)];mode=6 if i%2 else 7;valid=bool(i%37);cycle=(cycle+r.choice([0,1,1,1,6,102]))&0xffffffff
    a=dict(op='run',output=output.hex(),bits=bits,powers=powers,count=count,mode=mode,valid=valid,cycle=cycle);output=state.run(output,bits,powers,count,mode,valid,cycle)
   q['actions'].append(a);expected.append(dict(data=state.data.hex(),output=output.hex(),error=None))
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

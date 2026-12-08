"""Stateful Hasta symbol aggregation, parity, identity and button comparisons."""
import argparse,json,random,struct,subprocess,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'touch-re'))
from pen_hasta_digital import HastaDigital

def cases():
 from pen_digital_post import DigitalPost
 r=random.Random(20261202)
 for seq in range(300):
  data=bytearray(r.randbytes(0x1708));data[0x1588:0x1658]=bytes(0xd0);data[0x16d4]=r.randrange(2);struct.pack_into('<I',data,0x1658,r.randrange(4));mappings=[r.choice([0,4,8,128]) for _ in range(2)];thresholds=[r.randrange(2**32) for _ in range(2)];state=DigitalPost(data,mappings,thresholds);q=dict(kind='post',data=data.hex(),mappings=mappings,thresholds=thresholds,actions=[]);expected=[];cycle=r.randrange(2**32)
  for i in range(200):
   source=bytearray(r.randbytes(0x150));source[0xb0]=r.choice([0,1,4,4,4]);struct.pack_into('<i',source,0xd0,r.randrange(-1,5));source[0xdc]=r.randrange(3);source[0xdd]=r.randrange(3);source[0x118:0x120]=bytes(r.randrange(2) for _ in range(8));source[0x120]=r.choice([0,2,4,6,8]);source[0x128]=r.randrange(2);cycle=(cycle+r.choice([0,1,1,102]))&0xffffffff;struct.pack_into('<I',source,0x18,cycle)
   for off in (0xb8,0x1c):struct.pack_into('<I',source,off,r.choice([0,0,0,r.randrange(2**32)]))
   q['actions'].append(dict(source=source.hex()));state.update(source);expected.append(dict(data=state.data.hex(),error=None))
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

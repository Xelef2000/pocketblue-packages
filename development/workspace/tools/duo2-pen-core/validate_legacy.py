"""Stateful Hasta symbol aggregation, parity, identity and button comparisons."""
import argparse,json,random,struct,subprocess,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'touch-re'))
from pen_hasta_digital import HastaDigital

def cases():
 from pen_legacy_flow import LegacyDigital
 from pen_legacy_data import parse_data
 r=random.Random(20261203)
 for seq in range(300):
  data=bytearray(r.randbytes(0x34));struct.pack_into('<I',data,0x30,r.randrange(3));state=LegacyDigital(data);q=dict(data=data.hex(),actions=[]);expected=[]
  for i in range(200):
   output=r.randbytes(16)
   if i%31==0:a=dict(op='reset',output=output.hex());state.reset()
   elif i%13==0:a=dict(op='parse',output=output.hex());state.data=parse_data(state.data)
   else:
    mode=r.randrange(8);magnitudes=[r.choice([0,1,2**32-1,r.randrange(2**32)]) for _ in range(4)];signals=[r.randrange(-32768,32768) for _ in range(4)];threshold=r.choice([0,1,100,2**32-1,r.randrange(1000)]);mappings=[r.choice([0,4,8,128]) for _ in range(2)]
    a=dict(op='update',output=output.hex(),mode=mode,magnitudes=magnitudes,signals=signals,threshold=threshold,mappings=mappings);output=state.update(output,mode,magnitudes,signals,threshold,mappings)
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

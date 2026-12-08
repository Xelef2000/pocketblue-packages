"""Differential report scheduling, aliasing, split-gap and output-byte checks."""
import argparse,json,random,struct,subprocess,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'touch-re'))
from pen_report_manager import ReportManager

def cases():
 r=random.Random(20261117)
 def raw(n):return bytearray(r.randbytes(n))
 def report():
  s=raw(0xc8);struct.pack_into('<2i',s,0,r.randrange(-500,4000),r.randrange(-500,4000));struct.pack_into('<2I',s,0x94,r.randrange(4),r.randrange(3));struct.pack_into('<I',s,0xa8,r.randrange(6));return s
 for _ in range(300):
  data=raw(0x60);config=raw(0x90);struct.pack_into('<H',data,0x20,r.choice([0,100,500,1000]));struct.pack_into('<I',data,0x24,r.randrange(2));struct.pack_into('<H',data,0x30,r.choice([0,1,98,99,100,65535]));struct.pack_into('<2i',data,0x34,20000,20000);struct.pack_into('<2d',data,0x50,r.uniform(.1,3),r.uniform(.1,3));struct.pack_into('<2i',config,0x28,1000,1500);config[0x88]=r.randrange(2)
  s=ReportManager(data,config);actions=[];out=[]
  for _ in range(100):
   objects=[report() for _ in range(r.randrange(16))];reports=list(range(len(objects)));pending=next((i for i,x in enumerate(objects) if struct.unpack_from('<I',x,0x98)[0]==2),len(objects));pending=list(range(pending,len(objects)))
   if r.randrange(8)==0 and objects:pending=[0]
   current=report();output=raw(0x1d0);enabled=bool(r.randrange(2));a=dict(output=output.hex(),objects=[v.hex() for v in objects],reports=reports,pending=pending,current=current.hex(),enabled=enabled)
   try:
    result,freed=s.update(output,[objects[i] for i in reports],[objects[i] for i in pending],current,enabled);ids={id(v):i for i,v in enumerate(objects)};result=dict(ok=dict(output=result.hex(),freed=[ids[id(v)] for v in freed]))
   except ValueError:result=dict(error=True)
   actions.append(a);out.append(dict(data=s.data.hex(),result=result))
  yield dict(data=data.hex(),config=config.hex(),actions=actions),dict(ok=out)

def main():
 p=argparse.ArgumentParser();p.add_argument('binary',type=Path);p.add_argument('output',type=Path);a=p.parse_args();a.output.mkdir(exist_ok=False);expected=[]
 with (a.output/'queries.jsonl').open('w') as f:
  for q,r in cases():f.write(json.dumps(q)+'\n');expected.append(r)
 with (a.output/'queries.jsonl').open() as f,(a.output/'results.jsonl').open('w') as out:subprocess.run([str(a.binary.resolve())],stdin=f,stdout=out,check=True)
 actual=[json.loads(line) for line in (a.output/'results.jsonl').read_text().splitlines()];assert len(actual)==len(expected)
 for i,(x,y) in enumerate(zip(actual,expected)):
  if x!=y:
   (a.output/'mismatch.json').write_text(json.dumps(dict(case=i,actual=x,expected=y),indent=2));raise AssertionError(i)
 summary=dict(exact_queries=len(expected),actions=sum(len(x['ok']) for x in expected));(a.output/'verification.json').write_text(json.dumps(summary,indent=2)+'\n');print(summary)
if __name__=='__main__':main()

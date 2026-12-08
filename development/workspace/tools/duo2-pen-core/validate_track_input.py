"""Track preparation and calibrated coordinate conversion comparison."""
import argparse,json,random,struct,subprocess,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'touch-re'))
from pen_track_input import TrackInput

def word(v):return struct.unpack('<I',struct.pack('<f',v))[0]
def cases():
 r=random.Random(20261121)
 def raw(n):return bytearray(r.randbytes(n))
 for _ in range(300):
  data=raw(0x1708);cfg=raw(0x280);display=raw(0x58);split=raw(0x90);scaled=bool(r.randrange(2));offsets=[struct.unpack('<f',struct.pack('<f',r.uniform(-10,10)))[0] for _ in range(2)]
  for off in (0x16bc,0x154c):struct.pack_into('<I',data,off,r.randrange(2))
  struct.pack_into('<I',data,0x1658,r.randrange(6));struct.pack_into('<2i',data,0x10,20000,30000);struct.pack_into('<i',data,0x18,r.randrange(1000));struct.pack_into('<2f',data,0x12f0,r.uniform(-100,100),r.uniform(-100,100))
  struct.pack_into('<2I',display,0x20,20000,30000)
  for off in (0x38,0x48,0x50):struct.pack_into('<2f',display,off,r.uniform(-10,10),r.uniform(-10,10))
  struct.pack_into('<2i',split,0x28,10000,15000);cfg[0x245]=r.randrange(2);s=TrackInput(data,cfg,scaled,display,offsets,split);actions=[];out=[]
  for _ in range(150):
   op=r.choice(['translate','prepare','prepare','finish']);a=dict(op=op)
   try:
    if op=='translate':a.update(xy=[r.randint(-10000,40000),r.randint(-10000,40000)],relative=bool(r.randrange(2)));result=list(s.translate(*a['xy'],a['relative']))
    else:
     source=raw(0x180)
     for off in range(0x20,0x90,4):struct.pack_into('<i',source,off,r.randint(-10000,40000))
     struct.pack_into('<f',source,0x70,r.uniform(0,10))
     for off in (0xb4,0xc4,0xcc,0xd0,0xd8):struct.pack_into('<I',source,off,r.randrange(12))
     for off in (0xa8,0xac):struct.pack_into('<I',source,off,r.choice([3,6,7,10]))
     for off in (0xe1,0xe4,0xe6,0xee):source[off]=r.randrange(2)
     a['source']=source.hex()
     if op=='prepare':zero=raw(0x4d);a['zero']=zero.hex();result=s.prepare(source,zero).hex()
     else:result=s.finish(source)
    result=dict(ok=result)
   except ValueError:result=dict(error=True)
   actions.append(a);out.append(dict(data=s.data.hex(),result=result))
  yield dict(data=data.hex(),config=cfg.hex(),scaled=scaled,display=display.hex(),offsets=list(map(word,offsets)),split=split.hex(),actions=actions),dict(ok=out)

def main():
 p=argparse.ArgumentParser();p.add_argument('binary',type=Path);p.add_argument('output',type=Path);a=p.parse_args();a.output.mkdir(exist_ok=False);expected=[]
 with (a.output/'queries.jsonl').open('w') as f:
  for q,r in cases():f.write(json.dumps(q)+'\n');expected.append(r)
 with (a.output/'queries.jsonl').open() as f,(a.output/'results.jsonl').open('w') as out:subprocess.run([str(a.binary.resolve())],stdin=f,stdout=out,check=True)
 actual=[json.loads(line) for line in (a.output/'results.jsonl').read_text().splitlines()];assert len(actual)==len(expected)
 for i,(x,y) in enumerate(zip(actual,expected)):
  if x!=y:
   (a.output/'mismatch.json').write_text(json.dumps(dict(case=i,actual=x,expected=y),indent=2));raise AssertionError(i)
 summary=dict(exact_queries=len(expected),checks=45000);(a.output/'verification.json').write_text(json.dumps(summary,indent=2)+'\n');print(summary)
if __name__=='__main__':main()

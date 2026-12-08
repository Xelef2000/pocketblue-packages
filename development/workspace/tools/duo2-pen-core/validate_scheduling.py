"""Retained interpolation scheduling comparison, with shared report identities."""
import argparse,json,random,struct,subprocess,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'touch-re'))
from pen_interpolation_reset import PersistentInterpolation
from pen_interpolation_flow import PenReport,InterpolationProfile

def word(v):return struct.unpack('<Q',struct.pack('<d',v))[0]
def cases():
 r=random.Random(20261119)
 for seq in range(200):
  initial=bytearray(r.randbytes(0x118));profile=InterpolationProfile(r.uniform(0,2),r.randrange(500),r.randrange(2));s=PersistentInterpolation(initial,[],profile,[r.randrange(2**32) for _ in range(4)]);s.reset_buffers();s.reset_mode();counter=0
  for step in range(200):
   objects=[];ids={}
   def index(v):
    if id(v) not in ids:ids[id(v)]=len(objects);objects.append(v)
    return ids[id(v)]
   pending=list(map(index,s.pending));freed=list(map(index,s.freed));incoming=[]
   for _ in range(r.randrange(1,4)):
    v=bytearray(r.randbytes(0xc0));counter=(counter+1)&255;v[8]=counter
    struct.pack_into('<2i',v,0,r.randrange(20000),r.randrange(20000));struct.pack_into('<f',v,0xc,r.random());struct.pack_into('<2i',v,0x24,r.randrange(-100,100),r.randrange(-100,100));struct.pack_into('<20i',v,0x34,*[r.randrange(20000) for _ in range(20)]);struct.pack_into('<2H',v,0x84,*[r.choice([65535,r.randrange(36001)]) for _ in range(2)]);struct.pack_into('<2I',v,0x8c,r.choice([3,6,7,10]),r.choice([3,6,7,10]));struct.pack_into('<I',v,0x94,r.randrange(4));struct.pack_into('<I',v,0x98,r.randrange(3));struct.pack_into('<I',v,0xa0,r.choice([6,7,8,11]));struct.pack_into('<I',v,0xa8,r.randrange(6));v[0xad]=r.randrange(16);v[0xb6]=r.randrange(2);v[0xbc]=r.randrange(2)
    incoming.append(index(PenReport(v)))
   op=r.choice(['push']*15+['buffers','mode','angles']);full=bool(r.randrange(2));times=[(seq*200+step)*100000000+r.randrange(100000) for _ in range(10)];noisy=r.randrange(2);bounds=[0,20000,0,20000];calls=[]
   q=dict(op=op,data=s.data.hex(),pending=pending,freed=freed,statistics=list(s.statistics),weight=word(profile.weight),threshold=profile.pressure_threshold,triangle=profile.triangle_enabled,reports=[v.data.hex() for v in objects],incoming=incoming,times=times,noisy=noisy,bounds=bounds,full=full)
   def clock():value=times[len(calls)];calls.append(value);return value
   try:
    if op=='push':output=s.push([objects[i] for i in incoming],noisy_mode=noisy,bounds=bounds,clock=clock)
    else:getattr(s,{'buffers':'reset_buffers','mode':'reset_mode','angles':'reset_angles'}[op])(*([full] if op=='angles' else []));output=[]
    result=dict(ok=[ids[id(v)] for v in output])
   except (ValueError,IndexError):result=dict(error=True)
   expected=dict(ok=dict(data=s.data.hex(),pending=[ids[id(v)] for v in s.pending],freed=[ids[id(v)] for v in s.freed],statistics=list(s.statistics),reports=[v.data.hex() for v in objects],clock_calls=len(calls),result=result))
   yield q,expected
   if 'error' in result:s.reset_buffers();s.reset_mode()

def main():
 p=argparse.ArgumentParser();p.add_argument('binary',type=Path);p.add_argument('output',type=Path);a=p.parse_args();a.output.mkdir(exist_ok=False);expected=[]
 with (a.output/'queries.jsonl').open('w') as f:
  for q,r in cases():f.write(json.dumps(q)+'\n');expected.append(r)
 with (a.output/'queries.jsonl').open() as f,(a.output/'results.jsonl').open('w') as out:subprocess.run([str(a.binary.resolve())],stdin=f,stdout=out,check=True)
 actual=[json.loads(line) for line in (a.output/'results.jsonl').read_text().splitlines()];assert len(actual)==len(expected)
 for i,(x,y) in enumerate(zip(actual,expected)):
  if x!=y:
   (a.output/'mismatch.json').write_text(json.dumps(dict(case=i,actual=x,expected=y),indent=2));raise AssertionError(i)
 summary=dict(exact_queries=len(expected));(a.output/'verification.json').write_text(json.dumps(summary,indent=2)+'\n');print(summary)
if __name__=='__main__':main()

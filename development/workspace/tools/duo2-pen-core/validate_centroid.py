"""Compare signal-position arithmetic to the bounded independent reference."""
import argparse,json,random,struct,subprocess,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'touch-re'))
from pen_centroid import tail_centroid
from pen_active_centroid import active_centroids
from pen_hover_com import hover_com
from pen_coarse_angles import coarse_angles
from pen_ant_convert import convert_ant
from pen_antenna_region import region_index

def word(v):return struct.unpack('<Q',struct.pack('<d',v))[0]
def single(v):return struct.unpack('<I',struct.pack('<f',v))[0]
def cases():
 r=random.Random(20261126)
 for i in range(10000):
  values=[[r.choice([0,1,2**32-1,r.randrange(2**32)]) for _ in range(9)] for _ in range(2)]
  if i%11==0:values=[[1]*9,[0]*9]
  centres=[r.randrange(-128,128) for _ in range(2)];peaks=[r.randrange(10) for _ in range(2)];powers=[r.uniform(0,8) for _ in range(2)];tail=bool(i%2)
  result=active_centroids(values,centres,peaks,powers,tail)
  yield dict(op='active',values=values,centres=centres,peaks=peaks,powers=list(map(word,powers)),tail=tail),dict(ok=list(map(word,result)))
  v=values[0][:5] if i%9 else None
  yield dict(op='tail',values=v,centre=centres[0]),dict(ok=word(tail_centroid(v,centres[0])))
  v=[a[:5] for a in values];starts=[r.randrange(-1000,1000) for _ in range(2)];result=hover_com(v,starts)
  yield dict(op='hover',values=v,starts=starts),dict(ok=None if result is None else list(map(single,result)))
  x,y=[r.choice([0.,r.uniform(-100,100)]) for _ in range(2)];scales=[r.uniform(.00001,10) for _ in range(2)];gain=r.uniform(0,.01)
  yield dict(op='angles',x=word(x),y=word(y),scales=list(map(word,scales)),gain=word(gain)),dict(ok=list(map(word,coarse_angles(x,y,scales,gain))))
  value=r.uniform(-1000,1000);scale=r.uniform(-1e7,1e7);count=r.randrange(5);enabled=bool(r.randrange(5)==0);bypass=r.randrange(4);peak=r.randrange(256);width=r.randrange(2**32);gap=r.randrange(65536);starts=[r.randrange(256) for _ in range(count)];edges=[r.randrange(256) for _ in range(2)];seam=sorted([r.randrange(65536) for _ in range(2)]);flag=r.randrange(256)
  q=dict(op='convert',value=word(value),scale=word(scale),count=count,enabled=enabled,bypass=bypass,peak=peak,width=width,gap=gap,starts=starts,edges=edges,seam=seam,flag=flag)
  try:expected=dict(ok=list(convert_ant(value,scale,count,enabled,bypass,peak,width,gap,starts,edges,seam,flag)))
  except ValueError as e:expected=dict(error=str(e))
  yield q,expected
  counts=[r.randrange(257) for _ in range(2)];regions=[[r.randrange(256) for _ in range(c)] for c in counts];axis=r.randrange(2);antenna=r.randrange(256)
  yield dict(op='region',counts=counts,regions=regions,axis=axis,antenna=antenna),dict(ok=region_index(axis,antenna,counts,regions))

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

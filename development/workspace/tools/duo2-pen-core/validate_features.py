"""Predictor feature arithmetic, exact operation order and float-word checks."""
import argparse,json,random,struct,subprocess,sys,math
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'touch-re'))
from pen_ring_features import normalize_ring
from pen_voltage_normalization import normalize
from pen_model_features import model_features_samples
from pen_edge_ratios import edge_ratios
from pen_cross_features import cross_features
from pen_tip_normalizer import tip_normalizer
from pen_analog_zero_features import moments,features,quadratic

def word(v):return struct.unpack('<Q',struct.pack('<d',v))[0]
def single(v):return struct.unpack('<I',struct.pack('<f',v))[0]
def f32(v):return struct.unpack('<f',struct.pack('<f',v))[0]
def cases():
 r=random.Random(20261125)
 def vals(n):return [r.choice([0.,r.uniform(-1000,1000)]) for _ in range(n)]
 def powers(n):return [r.choice([0,r.randrange(2**32)]) for _ in range(n)]
 for i in range(10000):
  samples=powers(19)
  if i%17==0:samples[:9]=[0]*9
  yield dict(op='ring',samples=samples),dict(ok=list(map(word,normalize_ring(samples))))
  signals=[[powers(9) for _ in range(2)] for _ in range(2)];voltage=r.uniform(0,100);reference=r.uniform(.1,100);v=normalize(voltage,reference,*signals)
  yield dict(op='voltage',voltage=word(voltage),reference=word(reference),signals=signals),dict(ok=[[[word(x) for x in a] for a in s] for s in v])
  t,s,m=vals(5),vals(3),vals(5);c,p,a=r.uniform(-10,10),r.uniform(-10,10),r.uniform(-10,10);reference,ant,offset=r.randrange(-128,128),r.randrange(-128,128),r.randrange(256);v=model_features_samples(t,s,m,c,p,reference,ant,offset,a)
  yield dict(op='model',tip=list(map(word,t)),slope=list(map(word,s)),moment=list(map(word,m)),coarse=word(c),ring_position=word(p),reference=reference,antenna=ant,offset=offset,auxiliary=word(a)),dict(ok={str(k):word(v) for k,v in v.items()})
  t,c,g=powers(2),powers(3),powers(3);far=powers(1)[0];gain=r.uniform(0,100);v=edge_ratios(t,c,g,far,gain)
  yield dict(op='edge',tip=list(map(word,t)),cross=list(map(word,c)),ring=list(map(word,g)),far=word(far),gain=word(gain)),dict(ok=list(map(word,v)))
  t,g=vals(5),vals(9);v=cross_features(t,g)
  yield dict(op='cross',tip=list(map(word,t)),ring=list(map(word,g))),dict(ok=list(map(word,v)))
  a=[abs(x) for x in vals(10)];methods=[r.choice([3,4,6,7]) for _ in range(2)];h=r.choice([[-1.,-1.],vals(2)]);active,phase=r.randrange(256),r.randrange(4);v,hh,aa,mm=tip_normalizer(a,methods,h,active,phase)
  yield dict(op='tip',amplitudes=list(map(word,a)),methods=methods,history=list(map(word,h)),active=active,phase=phase),dict(ok=[word(v),list(map(word,hh)),aa,list(mm)])
  v=[f32(abs(x)) for x in vals(36)];prev=list(map(f32,vals(20)))
  if i%23==0:v[:9]=[0.]*9
  result=moments(v,prev)
  yield dict(op='moments',values=list(map(single,v)),previous=list(map(single,prev))),dict(ok=list(map(single,result)))
  offsets=vals(2);result=features(result,offsets)
  yield dict(op='features',moments=list(map(single,moments(v,prev))),offsets=list(map(word,offsets))),dict(ok=list(map(single,result)))
  yield dict(op='quadratic',values=list(map(single,result))),dict(ok=list(map(single,quadratic(result))))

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

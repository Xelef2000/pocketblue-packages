"""Stateful Hasta symbol aggregation, parity, identity and button comparisons."""
import argparse,json,random,struct,subprocess,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'touch-re'))
from pen_hasta_digital import HastaDigital

def word(v):return struct.unpack('<Q',struct.pack('<d',v))[0]
def cases():
 from pen_post_resets import digital_reset,zero_force_reset,border_reset
 from pen_smoothing_reset import smoothing_scalars,initial_matrices
 from pen_ring_features import alternate_ring
 from pen_ring_history import RingHistory
 r=random.Random(20261206)
 yield dict(op='matrices'),dict(ok=[[o,rows,cols,list(map(word,v))] for o,(rows,cols,v) in initial_matrices().items()])
 for i in range(5000):
  for name,size,fn in [('digital',0xd0,digital_reset),('zero',0x2f8,zero_force_reset),('border',0x110,border_reset),('smoothing',0x250,smoothing_scalars)]:
   d=r.randbytes(size);yield dict(op=name,data=d.hex()),dict(ok=fn(d).hex())
  methods=[r.randrange(10) for _ in range(2)];yield dict(op='alternate',methods=methods),dict(ok=alternate_ring(methods))
 for seq in range(300):
  h=RingHistory(r.choice([3.,r.uniform(-100,100)]),r.choice([3.,r.uniform(-100,100)]),r.choice([0,1,40,2**32-1]),r.randrange(12),r.randrange(256));q=dict(op='history',x=word(h.x),y=word(h.y),remaining=h.remaining,recovery=h.recovery,force=h.force,actions=[]);out=[]
  for i in range(200):
   op=r.choice(['reset','start','missing','get','set','use','force','during','valid']);a=dict(op=op)
   if op=='set':
    x,y=[r.choice([3.,0.,float('nan'),r.uniform(-100,100)]) for _ in range(2)];a.update(x=word(x),y=word(y));v=h.set_history(x,y)
   else:v=getattr(h,{'missing':'missing_signal','get':'get_history','use':'use_history','force':'force_centroids','during':'during_corruption','valid':'valid_history'}.get(op,op))()
   if op=='get':v=list(map(word,v))
   q['actions'].append(a);out.append(dict(x=word(h.x),y=word(h.y),remaining=h.remaining,recovery=h.recovery,force=h.force,result=v))
  yield q,dict(ok=out)

def main():
 p=argparse.ArgumentParser();p.add_argument('binary',type=Path);p.add_argument('output',type=Path);a=p.parse_args();a.output.mkdir(exist_ok=False)
 proc=subprocess.Popen([str(a.binary.resolve()),'--stream'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True);n=0
 with (a.output/'queries.jsonl').open('w') as queries,(a.output/'results.jsonl').open('w') as results:
  for q,expected in cases():
   line=json.dumps(q)+'\n';queries.write(line);proc.stdin.write(line);proc.stdin.flush();line=proc.stdout.readline();results.write(line);actual=json.loads(line)
   if actual!=expected:
    (a.output/'mismatch.json').write_text(json.dumps(dict(case=n,query=q,actual=actual,expected=expected)));raise AssertionError(n)
   n+=len(q.get('actions',[None]))
 proc.stdin.close();assert proc.wait()==0
 result=dict(exact_actions=n);(a.output/'verification.json').write_text(json.dumps(result,indent=2)+'\n');print(result)
if __name__=='__main__':main()

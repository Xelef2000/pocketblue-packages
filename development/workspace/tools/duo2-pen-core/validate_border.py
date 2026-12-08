"""Complete border graph comparison including free-list state and raw bytes."""
import argparse,json,random,struct,subprocess,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'touch-re'))
from pen_border_flow import BorderFlow,Node

def cases():
 r=random.Random(20261118)
 def raw(n):return bytearray(r.randbytes(n))
 def graph(nodes):return [dict(id=n.token,data=n.data.hex(),next=n.next.token if n.next else 0) for n in nodes]
 for case in range(20000):
  data=raw(0x110);cfg=raw(0x20);nodes=[Node(i+1,raw(0xc8)) for i in range(8)];phase=r.randrange(4);count=r.randrange(4)
  struct.pack_into('<2Q',data,0x10,5,6)
  struct.pack_into('<h4B',data,0x20,r.randrange(100),int(phase==3),int(phase in (1,2)),int(phase==0 and case%2),2 if phase==2 else 1 if phase==1 or phase==0 and case%2 else 0)
  struct.pack_into('<If',data,0x28,r.choice([1,2,4,8,3,6,9,12]),r.uniform(1,50))
  for offset in (0x30,0x5c,0xf8,0x100):struct.pack_into('<2i',data,offset,r.randrange(-200,2200),r.randrange(-200,3200))
  struct.pack_into('<3B',data,0x108,r.randrange(256),r.randrange(2),r.randrange(2))
  struct.pack_into('<5h',cfg,4,*[r.randrange(100) for _ in range(5)]);struct.pack_into('<6h',cfg,0xe,*[r.randrange(50) for _ in range(6)]);cfg[0x1c]=r.randrange(2)
  for i,n in enumerate(nodes):
   for offset in (0,0x2c):struct.pack_into('<2i',n.data,offset,r.randrange(-250,2250),r.randrange(-250,3250))
   struct.pack_into('<I',n.data,0xa8,r.randrange(6));struct.pack_into('<I',n.data,0x98,r.randrange(3));n.link(nodes[i+1] if i+1<count or i==6 else None)
  free_head=nodes[6] if case%11 else None;failures=0;head=nodes[0] if count else None;acquisition=r.randrange(5);bounds=[0,2000,0,3000]
  q=dict(data=data.hex(),config=cfg.hex(),first=5,second=6,nodes=graph(nodes),free_head=free_head.token if free_head else 0,allocation_failures=failures,head=head.token if head else 0,acquisition=acquisition,bounds=bounds)
  def allocate():
   nonlocal free_head,failures
   n=free_head
   if n is None:failures=(failures+1)&0xffffffff;return None
   free_head=n.next;n.link(None);return n
  def free(n):
   nonlocal free_head
   n.link(free_head);free_head=n
  s=BorderFlow(data,cfg,nodes[4],nodes[5],allocate,free)
  try:result=s.update(head,acquisition,bounds);result=dict(ok=result.token if result else 0)
  except ValueError:result=dict(error=True)
  yield q,dict(ok=dict(data=s.data.hex(),first=s.first.token if s.first else 0,second=s.second.token if s.second else 0,nodes=graph(nodes),free_head=free_head.token if free_head else 0,allocation_failures=failures,result=result))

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

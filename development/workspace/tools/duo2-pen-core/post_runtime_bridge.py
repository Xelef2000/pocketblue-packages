"""Captured normal-mode whole postprocessing validation; never used live."""
import copy,json
contexts=[]
def observe(worker,q):
 if not contexts:return
 c=contexts[-1]
 if 'distance_config' in q:c['zero_query']=copy.deepcopy(q)
 elif 'profile' in q and 'sources' in q:c['speed_query']=copy.deepcopy(q)
 elif q.get('op')=='flow' and 'track_config' in q:c['track_query']=copy.deepcopy(q)
 elif q.get('op')=='report_pipeline':c['pipeline']=copy.deepcopy(q)
def normalized(d):
 d=bytearray(d)
 for base,start,end in [(0xcb8,0x10,0x58),(0xcb8,0x2d8,0x2e0),(0xcb8,0x2f0,0x2f8),(0xfb0,8,0x38),(0xfb0,0x40,0x70),(0x11a0,0,0x20),(0x12c0,0x48,0x60),(0x12c0,0x78,0x90),(0x12c0,0xc0,0x200),(0x1510,0,0x18)]:d[base+start:base+end]=bytes(end-start)
 return d.hex()
def replacements(ask,worker,counts,path):
 import reference_pen_outer_post_hook as ref
 original=ref.make_outer_post;stream=path.open('x')
 def make(r):
  oracle,reset,stats=original(r)
  def run(obj,out,source):
   c=dict(post_data=bytes(r.uc.mem_read(obj,0x1708)).hex(),post_output=bytes(r.uc.mem_read(out,0x1d0)).hex(),post_source=bytes(r.uc.mem_read(source,0x180)).hex(),pressure_enabled=r.read(r.symbol('g_IsPenPressureEnabled'),'<B')[0],injected=r.read(r.symbol('g_dbgInjectedPenId'),'<I')[0]);contexts.append(c)
   try:result=oracle(obj,out,source)
   finally:contexts.pop()
   if all(k in c for k in ('pipeline','zero_query','speed_query','track_query')):
    q=c.pop('pipeline');q.update(c);q['op']='post_runtime'
    expected=dict(ok=dict(data=normalized(r.uc.mem_read(obj,0x1708)),output=bytes(r.uc.mem_read(out,0x1d0)).hex(),error=None));actual=ask(worker,q);counts['post_runtime']+=1
    if counts['post_runtime']<=2000 or actual!=expected:stream.write(json.dumps(dict(query=q,expected=expected))+'\n');stream.flush()
    if actual!=expected:raise ValueError('native concrete post runtime differs from reference')
   return result
  return run,reset,stats
 return [(original,make)]

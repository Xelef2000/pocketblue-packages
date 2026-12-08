"""Native smoothing-loop validation with owned histories instead of pointer headers."""
import json
from filter_flow_bridge import kalman_snapshot

def replacements(ask,worker,counts,path):
 import reference_direct_smoothing as ref
 original=ref.make_direct_smoothing;stream=path.open('x')
 def make(r):
  oracle,stats=original(r);filters={}
  position=dict(zip(oracle.__code__.co_freevars,(c.cell_contents for c in oracle.__closure__)))['position']
  closure=dict(zip(position.__code__.co_freevars,(c.cell_contents for c in position.__closure__)))
  reference_filters=closure.get('reference_filters',closure.get('filters'))
  def state(obj):
   data=bytearray(r.uc.mem_read(obj,0x258));histories=[]
   for a in range(2):
    base=obj+0x38+a*0x30;begin,end,capacity=r.read(base+0x10,'<3Q')
    if not begin<=end<=capacity or (end-begin)%16 or end-begin>79*16:raise ValueError('Invalid angle history layout')
    entries=[r.read(p,'<Qi') for p in range(begin,end,16)]
    if sorted(age for _,age in entries)!=list(range(len(entries))):raise ValueError('Unmodeled angle-history ages')
    histories.append([v for v,age in sorted(entries,key=lambda pair:-pair[1])]);data[0x48+a*0x30:0x60+a*0x30]=bytes(24)
   return data.hex(),histories
  def run(obj,head,aux):
   get=lambda p,f:r.read(p,f)[0];cfg=get(obj,'<Q');speed=get(obj+0x10,'<Q');override=r.symbol('_ZN28HastaPostProcessingSmoothing12mCliIirAlphaE');pointers=[];p=head
   while p:
    if p in pointers or len(pointers)>=4096:raise ValueError('Invalid smoothing report chain')
    pointers.append(p);p=get(p+0x18,'<Q')
   data,histories=state(obj)
   q=dict(op='smoothing',data=data,histories=histories,aux=bytes(r.uc.mem_read(aux,0x2e)).hex(),reports=[bytes(r.uc.mem_read(p,0xc8)).hex() for p in pointers],incoming=list(range(len(pointers))),settings=bytes(r.uc.mem_read(cfg,0x2e8)).hex(),speeds=list(r.read(speed+0x50,'<2I')),edge_override=get(override,'<I') if get(override+4,'<B') else None,normal_override=get(override+8,'<I') if get(override+12,'<B') else None,kalman=filters.get(obj),jitter_limit=get(r.symbol('_ZN28HastaPostProcessingSmoothing29mJitterRestrictorCounterLimitE'),'<I'),position_offset=list(r.read(r.symbol('_ZN28HastaPostProcessingSmoothing27mCliPenPositionOffsetConfigE'),'<2i')))
   error=None
   try:result=oracle(obj,head,aux)
   except ValueError as e:error=str(e);result=head
   data,histories=state(obj);expected=dict(ok=dict(data=data,histories=histories,aux=bytes(r.uc.mem_read(aux,0x2e)).hex(),reports=[bytes(r.uc.mem_read(p,0xc8)).hex() for p in pointers],kalman=kalman_snapshot(reference_filters.get(obj)),error=error))
   actual=ask(worker,q);counts['smoothing_flow']+=1
   if 'ok' in actual:filters[obj]=actual['ok']['kalman']
   if counts['smoothing_flow']<=2000 or actual!=expected:stream.write(json.dumps(dict(query=q,expected=expected))+'\n');stream.flush()
   if actual!=expected:raise ValueError('native smoothing loop differs from reference')
   if error:raise ValueError(error)
   return result
  return run,stats
 return [(original,make)]

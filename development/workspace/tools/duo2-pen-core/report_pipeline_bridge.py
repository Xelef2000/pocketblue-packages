"""Whole native report-chain validation inside the existing offline outer-post driver."""
import json,struct
from filter_flow_bridge import kalman_snapshot

def replacements(ask,worker,counts,path):
 import reference_pen_outer_post_hook as outer
 import reference_pen_report_manager_hook as manager
 original=outer.make_outer_post;original_manager=manager.run_report_manager;stream=path.open('x');contexts=[]
 def cells(fn):return dict(zip(fn.__code__.co_freevars,fn.__closure__ or []))
 def values(fn):return {k:v.cell_contents for k,v in cells(fn).items()}
 def smooth(r,obj):
  data=bytearray(r.uc.mem_read(obj,0x258));histories=[]
  for a in range(2):
   begin,end,capacity=r.read(obj+0x48+a*0x30,'<3Q')
   if not begin<=end<=capacity or (end-begin)%16 or end-begin>79*16:raise ValueError('Invalid angle history layout')
   entries=[r.read(p,'<Qi') for p in range(begin,end,16)]
   if sorted(age for _,age in entries)!=list(range(len(entries))):raise ValueError('Unmodeled angle-history ages')
   histories.append([v for v,age in sorted(entries,key=lambda p:-p[1])]);data[0x48+a*0x30:0x60+a*0x30]=bytes(24)
  return data.hex(),histories
 def chain(r,head,tokens):
  seen=set();ids=[]
  while head:
   if head in seen or head not in tokens:raise ValueError('invalid report arena chain')
   seen.add(head);ids.append(tokens.index(head));head=r.read(head+0x18,'<Q')[0]
  return ids
 def normalized(r,obj,size,start,end):
  data=bytearray(r.uc.mem_read(obj,size));data[start:end]=bytes(end-start);return data.hex()
 def state(r,base,tokens,filters):
  get=lambda p,f:r.read(p,f)[0];buffers=get(base+0x1048,'<Q');data,histories=smooth(r,base+0x12c0)
  return dict(data=data,histories=histories,kalman=kalman_snapshot(filters.get(base+0x12c0)),reports=[bytes(r.uc.mem_read(p,0xc8)).hex() for p in tokens],border_data=bytes(r.uc.mem_read(base+0x1090,0x110)).hex(),first=get(base+0x10a0,'<Q'),second=get(base+0x10a8,'<Q'),free_head=get(buffers+0xc80,'<Q'),allocation_failures=get(buffers+0xc88,'<I'),interp_data=normalized(r,base+0x11a0,0x118,0,0x20),interp_pending=chain(r,get(base+0x11b0,'<Q'),tokens),statistics=list(r.read(base+0x16f0,'<4I')),suspension_pending=chain(r,get(base+0x1518,'<Q'),tokens),outbound_data=bytes(r.uc.mem_read(base+0x1528,0x60)).hex())
 def make(r):
  run,reset,stats=original(r);closure=cells(run);interpolation=closure['interpolation'].cell_contents;smoothing=closure['smoothing'].cell_contents
  while 'position' not in values(smoothing):smoothing=values(smoothing)['oracle']
  position=values(smoothing)['position'];position_values=values(position);filters=position_values.get('reference_filters',position_values.get('filters'))
  def interp(address,obj,first=0,noisy=0,bounds=0,statistics=0,full=False):
   if address!=0x5eae74:return interpolation(address,obj,first,noisy,bounds,statistics,full)
   ctx=contexts[-1];base=ctx['base'];get=lambda p,f:r.read(p,f)[0];buffers=get(base+0x1048,'<Q');tokens=[buffers+i*0xc8 for i in range(16)];q=state(r,base,tokens,filters);smoother=base+0x12c0;cfg=get(smoother,'<Q');speed=get(smoother+0x10,'<Q');override=r.symbol('_ZN28HastaPostProcessingSmoothing12mCliIirAlphaE');profile=get(obj,'<Q')
   q.update(op='report_pipeline',tokens=tokens,head=first,noisy=noisy,bounds=list(r.read(bounds,'<4i')),acquisition=get(ctx['source']+0x130,'<I'),border_config=bytes(r.uc.mem_read(get(base+0x1098,'<Q'),0x20)).hex(),outbound_config=bytes(r.uc.mem_read(get(base+0x1550,'<Q'),0x90)).hex(),weight=struct.unpack('<Q',struct.pack('<d',get(profile+0x30,'<f')))[0],pressure_threshold=get(profile+0x6c,'<H'),triangle=get(profile+0x8b,'<B'),settings=bytes(r.uc.mem_read(cfg,0x2e8)).hex(),speeds=list(r.read(speed+0x50,'<2I')),edge_override=get(override,'<I') if get(override+4,'<B') else None,normal_override=get(override+8,'<I') if get(override+12,'<B') else None,jitter_limit=get(r.symbol('_ZN28HastaPostProcessingSmoothing29mJitterRestrictorCounterLimitE'),'<I'),position_offset=list(r.read(r.symbol('_ZN28HastaPostProcessingSmoothing27mCliPenPositionOffsetConfigE'),'<2i')),output=bytes(r.uc.mem_read(ctx['output'],0x1d0)).hex(),aux=bytes(r.uc.mem_read(ctx['output']+0x190,0x2e)).hex(),incoming=[],times=[])
   ctx.update(query=q,tokens=tokens,filters=filters)
   key='_ZNSt3__16chrono12steady_clock3nowEv';clock=r.callbacks[key]
   def now():v=clock();q['times'].append(v);return v
   r.callbacks[key]=now
   try:return interpolation(address,obj,first,noisy,bounds,statistics,full)
   finally:r.callbacks[key]=clock
  closure['interpolation'].cell_contents=interp
  def wrapped(obj,out,source):
   contexts.append(dict(base=obj,output=out,source=source))
   try:return run(obj,out,source)
   finally:contexts.pop()
  return wrapped,reset,stats
 def report(r,obj,out,head,pending,current,enabled):
  ctx=contexts[-1] if contexts else None
  if ctx and 'query' in ctx:
   q=ctx['query'];q.update(current=bytes(r.uc.mem_read(current,0xc8)).hex(),enabled=bool(enabled&1))
  result=original_manager(r,obj,out,head,pending,current,enabled)
  if ctx and 'query' in ctx:
   expected=state(r,ctx['base'],ctx['tokens'],ctx['filters']);expected.update(output=bytes(r.uc.mem_read(out,0x1d0)).hex(),error=None);expected=dict(ok=expected);actual=ask(worker,q);counts['report_pipeline']+=1
   if counts['report_pipeline']<=2000 or actual!=expected:stream.write(json.dumps(dict(query=q,expected=expected))+'\n');stream.flush()
   if actual!=expected:raise ValueError('native shared report pipeline differs from reference')
   del ctx['query']
  return result
 return [(original,make),(original_manager,report)]

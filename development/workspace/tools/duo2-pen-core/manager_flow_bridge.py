"""Manager orchestration validation with checked process/post/telemetry providers.

Providers compare their complete incoming state before applying reference stage
results; this checks manager sequencing independently of stage implementation.
"""
import json
contexts=[]
def replacements(ask,worker,counts,path):
 import reference_pen_manager_flow_hook as ref
 import reference_pen_manager_stats_hook as stats_module
 original=ref.make_manager_flow;original_stats=stats_module.run_manager_stats;stream=path.open('x')
 def snapshot(r,c):
  return dict(manager=bytes(r.uc.mem_read(c['obj'],0x3510)).hex(),history=bytes(r.uc.mem_read(c['history'],0x170)).hex(),source=bytes(r.uc.mem_read(c['source'],0x1352)).hex())
 def event(r,c,kind,fn,*args):
  before=snapshot(r,c);c['depth']+=1
  try:result=fn(*args)
  finally:c['depth']-=1
  c['events'].append(dict(kind=kind,before=before,after=snapshot(r,c)));return result
 def telemetry(r,address,obj,source=0):
  if not contexts:return original_stats(r,address,obj,source)
  c=contexts[-1];kind={0x361e48:'general',0x362aec:'window',0x362c38:'smoothing'}[address]
  return event(r,c,kind,original_stats,r,address,obj,source)
 def make(r):
  oracle,stats=original(r);cells=dict(zip(oracle.__code__.co_freevars,oracle.__closure__))
  for name in ('process','post'):
   fn=cells[name].cell_contents
   def wrapped(*args,fn=fn,name=name):return event(r,contexts[-1],name,fn,*args)
   cells[name].cell_contents=wrapped
  def run(obj,source,enabled):
   get=lambda p,f:r.read(p,f)[0];history=get(obj+0x34f8,'<Q');feedback=get(0xc2e080,'<Q');guard=get(0xc2e078,'<Q');cfg=get(get(0xc2df90,'<Q'),'<Q');mode=get(source+0x30,'<I');posture=get(0xc2dfd0,'<Q');routing=get(cfg+0x38,'<B')>2
   extended=bool(get(feedback+0x348,'<B'));mi=bool(get(0xd20b40,'<B')&1) if extended else False;ci=bool(get(get(0xc2df88,'<Q'),'<B')&1) if extended and mi else False
   c=dict(obj=obj,source=source,history=history,events=[],depth=0);q=snapshot(r,c)
   q.update(feedback=bytes(r.uc.mem_read(feedback,0x350)).hex(),feedback_address=feedback,initialized=bool(get(guard,'<B')&1),previous=get(0xd2a140,'<I'),random_initialized=bool(get(get(0xc2e988,'<Q'),'<B')),debug_identity=get(0xd1d620,'<I'),table=[list(r.uc.mem_read(0x2a3798+i*8,8)) for i in range(49)],unsigned=get(cfg+0xcd0,'<B'),relative=get(get(0xc2e410,'<Q')+mode*2,'<H') if mode<17 else 0,pi=get(0xa0eb0,'<Q'),axis_order=get(cfg+0x48,'<B'),flip=[get(get(obj+o,'<Q'),'<B') for o in (0x1c0,0x1c8)],swap=get(get(obj+0x1d0,'<Q'),'<B'),dimensions=list(r.read(obj+0x150,'<2I')),routing=routing,gap=get(posture+0x30,'<I') if routing else 0,width=get(cfg+0x68,'<I') if routing else 0,left=get(posture+4,'<I') if routing else 0,fold=get(posture+0x20,'<B') if routing else 0,relative_routing=bool(get(cfg+0x863,'<B')) if routing else False,manager_initialized=mi,configuration_initialized=ci,manager_bytes=list(r.uc.mem_read(0xd1d630+0x350c,2)) if mi else [0,0],flag=bool(get(cfg+0xa062,'<B')) if ci else False,border_defaults=bytes(r.uc.mem_read(0x12a678,8)).hex(),enabled=bool(enabled&1),random_available=all(k in r.callbacks for k in ('rand','srand')))
   callbacks={}
   for name,kind in [('time','time'),('rand','random'),('srand','seed'),('clock_gettime','end_clock'),('research_storage_write','persist')]:
    if name not in r.callbacks:continue
    old=r.callbacks[name];callbacks[name]=old
    def callback(*args,old=old,kind=kind):
     result=old(*args)
     if c['depth']==0:
      e=dict(kind=kind)
      if kind=='seed':e['value']=args[0]&0xffffffff
      elif kind=='random':e['value']=((result+2**31)%2**32)-2**31
      elif kind=='time':e['value']=result
      elif kind=='persist':e['data']=bytes(r.uc.mem_read(args[2],args[3])).hex()
      c['events'].append(e)
     return result
    r.callbacks[name]=callback
   contexts.append(c)
   try:result=oracle(obj,source,enabled)
   finally:contexts.pop();r.callbacks.update(callbacks)
   q['events']=c['events'];expected=snapshot(r,c);expected.update(feedback=bytes(r.uc.mem_read(feedback,0x350)).hex(),initialized=bool(get(guard,'<B')&1),previous=get(0xd2a140,'<I'),random_initialized=bool(get(get(0xc2e988,'<Q'),'<B')),debug_identity=get(0xd1d620,'<I'),value=bool(enabled&1),error=None);expected=dict(ok=expected)
   actual=ask(worker,q);counts['manager_flow']+=1
   if counts['manager_flow']<=2000 or actual!=expected:stream.write(json.dumps(dict(query=q,expected=expected))+'\n');stream.flush()
   if actual!=expected:raise ValueError('native manager orchestration differs from reference')
   return result
  return run,stats
 return [(original,make),(original_stats,telemetry)]

"""Offline final report packing with explicit native timestamp state."""
import struct

def replacements(ask,worker,counts):
 import reference_pen_manager_report_hook,reference_pen_manager_prepare_hook,reference_pen_manager_output_hook
 def prepare(r,obj,source,out,timestamp,transform):
  get=lambda p,fmt:r.read(p,fmt)[0]
  cfg=get(get(0xC2DF90,'<Q'),'<Q')
  counts['manager_report_prepare']+=1
  q=dict(source=bytes(r.uc.mem_read(source,20)).hex(),output=bytes(r.uc.mem_read(out,32)).hex(),previous=get(0xD2A140,'<I'),timestamp=timestamp&65535,transform=transform&255,pi=struct.unpack('<Q',r.uc.mem_read(0xA0EB0,8))[0],axis_order=get(cfg+0x48,'<B'),flip=[get(get(obj+off,'<Q'),'<B') for off in (0x1C0,0x1C8)],swap=get(get(obj+0x1D0,'<Q'),'<B'),dimensions=list(r.read(obj+0x150,'<2I')))
  result=ask(worker,q)
  if 'error' in result:raise ValueError(result['error'])
  state=result['ok'];r.uc.mem_write(source,bytes.fromhex(state['source']));r.uc.mem_write(out,bytes.fromhex(state['output']));r.write(0xD2A140,'<I',state['previous'])
  if state['error'] is not None:raise ValueError(state['error'])
 original=reference_pen_manager_prepare_hook.run_manager_prepare
 def route(r,address,args):
  if address!=0x3652D4:return original(r,address,args)
  obj,source=args[:2];get=lambda p,fmt:r.read(p,fmt)[0]
  database=get(0xC2DF90,'<Q')
  if not get(get(0xC2DF88,'<Q'),'<B')&1:raise ValueError('manager preparation requires initialized private configuration')
  cfg=get(database,'<Q');enabled=get(cfg+0x38,'<B')>2
  posture=None
  if enabled:
   posture=get(0xC2DFD0,'<Q');guard=get(0xC2DFC8,'<Q')
   if not get(guard,'<B')&1:r.write(posture+0x38,'<2Q',0,0);r.write(guard,'<B',1)
  counts['manager_report_route']+=1
  result=ask(worker,dict(op='route',output=bytes(r.uc.mem_read(source,32)).hex(),enabled=enabled,gap=get(posture+0x30,'<I') if enabled else 0,width=get(cfg+0x68,'<I') if enabled else 0,left=get(posture+4,'<I') if enabled else 0,fold=get(posture+0x20,'<B') if enabled else 0,relative=bool(get(cfg+0x863,'<B')) if enabled else False))
  if 'error' in result:raise ValueError(result['error'])
  state=result['ok'];r.uc.mem_write(source,bytes.fromhex(state['output']))
  if state['region'] is not None:r.write(obj+0x144,'<I',state['region'])
 def update(r,obj):
  get=lambda p,fmt:r.read(p,fmt)[0]
  count=get(obj+0x47F,'<B')
  if count>9:raise ValueError('pen report count outside nine-report layout')
  counts['manager_report_update']+=1
  if count==0:r.write(obj,'<B',0);return
  cfg=get(get(0xC2DF90,'<Q'),'<Q')
  if not get(get(0xC2DF88,'<Q'),'<B')&1:raise ValueError('manager preparation requires initialized private configuration')
  enabled=get(cfg+0x38,'<B')>2
  posture=get(0xC2DFD0,'<Q') if enabled else None
  q=dict(op='update',manager=bytes(r.uc.mem_read(obj,0x3510)).hex(),previous=get(0xD2A140,'<I'),pi=struct.unpack('<Q',r.uc.mem_read(0xA0EB0,8))[0],axis_order=get(cfg+0x48,'<B'),flip=[get(get(obj+off,'<Q'),'<B') for off in (0x1C0,0x1C8)],swap=get(get(obj+0x1D0,'<Q'),'<B'),dimensions=list(r.read(obj+0x150,'<2I')),identity=get(get(obj+0x34F8,'<Q')+0x30,'<I'),enabled=enabled,gap=get(posture+0x30,'<I') if enabled else 0,width=get(cfg+0x68,'<I') if enabled else 0,left=get(posture+4,'<I') if enabled else 0,fold=get(posture+0x20,'<B') if enabled else 0,relative=bool(get(cfg+0x863,'<B')) if enabled else False)
  result=ask(worker,q)
  if 'error' in result:raise ValueError(result['error'])
  state=result['ok'];r.uc.mem_write(obj,bytes.fromhex(state['manager']));r.write(0xD2A140,'<I',state['previous'])
  if state['error'] is not None:raise ValueError(state['error'])
  if enabled:
   guard=get(0xC2DFC8,'<Q')
   if not get(guard,'<B')&1:r.write(posture+0x38,'<2Q',0,0);r.write(guard,'<B',1)
 return [(reference_pen_manager_report_hook.prepare_report,prepare),(original,route),(reference_pen_manager_output_hook.update_reporter,update)]

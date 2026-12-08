"""Offline feedback snapshots; never opens a hardware transport."""
def replacements(ask,worker,counts):
 import reference_pen_feedback_data_hook as data_hook
 import reference_pen_manager_feedback_hook as manager_hook
 def call(q):
  counts['feedback_'+q['op']]+=1
  result=ask(worker,q)
  if 'error' in result:raise ValueError(result['error'])
  return result['ok']
 def instance(r):
  obj=r.read(0xC2E080,'<Q')[0];guard=r.read(0xC2E078,'<Q')[0]
  initialized=bool(r.read(guard,'<B')[0]&1)
  if initialized:return obj
  state=call(dict(op='initialize',data=bytes(r.uc.mem_read(obj,0x350)).hex(),initialized=False,address=obj))
  r.uc.mem_write(obj,bytes.fromhex(state['data']))
  if state['error']:raise ValueError(state['error'])
  r.write(guard,'<B',int(state['initialized']));return obj
 def debug(r,obj,identity):
  state=call(dict(op='debug',data=bytes(r.uc.mem_read(obj,0x350)).hex(),previous=r.read(0xD1D620,'<I')[0],identity=identity&0xffffffff))
  r.uc.mem_write(obj,bytes.fromhex(state['data']));r.write(0xD1D620,'<I',state['previous'])
  if state['error']:raise ValueError(state['error'])
 def data(r,address,args):
  obj,source,extra=args[:3];get=lambda p,f:r.read(p,f)[0]
  if address==0x360818:
   feedback=instance(r)
   return int(call(dict(op='eligible',data=bytes(r.uc.mem_read(feedback,0x350)).hex(),manager=bytes(r.uc.mem_read(obj,0x3510)).hex(),source=source&0xffffffff)))
  if address!=0x2F6DC0:raise ValueError('unsupported pen feedback entry')
  extended=bool(get(obj+0x348,'<B'));mi=bool(get(0xD20B40,'<B')&1) if extended else False
  ci=bool(get(get(0xC2DF88,'<Q'),'<B')&1) if extended and mi else False
  q=dict(op='store',data=bytes(r.uc.mem_read(obj,0x350)).hex(),payload=bytes(r.uc.mem_read(source,32)).hex(),extra=bytes(r.uc.mem_read(extra,12)).hex(),manager_initialized=mi,configuration_initialized=ci,manager_bytes=list(r.uc.mem_read(0xD1D630+0x350C,2)) if mi else [0,0],flag=bool(get(get(get(0xC2DF90,'<Q'),'<Q')+0xA062,'<B')) if ci else False)
  state=call(q);r.uc.mem_write(obj,bytes.fromhex(state['data']))
  if state['error']:raise ValueError(state['error'])
 def make(r):
  payload,extra=r.alloc(32),r.alloc(12)
  def run(obj,source):
   get=lambda p,f:r.read(p,f)[0]
   if not data(r,0x360818,[obj,get(source+0x30,'<I'),0]):return
   state=call(dict(op='payload',data=bytes(0x350).hex(),manager=bytes(r.uc.mem_read(obj,0x3510)).hex(),source=bytes(r.uc.mem_read(source,0x1352)).hex(),history=bytes(r.uc.mem_read(get(obj+0x34F8,'<Q'),0x170)).hex()))
   r.uc.mem_write(obj,bytes.fromhex(state['manager']));r.uc.mem_write(payload,bytes.fromhex(state['payload']));r.uc.mem_write(extra,bytes.fromhex(state['extra']))
   feedback=instance(r);identity=get(obj+0x474,'<I')
   if identity:debug(r,feedback,identity)
   data(r,0x2F6DC0,[feedback,payload,extra])
  return run
 return [(data_hook.feedback_instance,instance),(data_hook.run_feedback_data,data),(manager_hook.send_debug_identity,debug),(manager_hook.make_manager_feedback,make)]

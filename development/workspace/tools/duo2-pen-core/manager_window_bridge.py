"""Offline manager window preparation over bounded native snapshots."""
def replacements(ask,worker,counts,fallback=None):
 import reference_pen_manager_prepare_hook,reference_pen_manager_tracking_hook
 original=reference_pen_manager_prepare_hook.run_manager_prepare
 def prepare(r,address,args):
  if address!=0x361554:return (fallback or original)(r,address,args)
  obj,source=args[:2];get=lambda p,fmt:r.read(p,fmt)[0]
  database=get(0xC2DF90,'<Q')
  if not get(get(0xC2DF88,'<Q'),'<B')&1:raise ValueError('manager preparation requires initialized private configuration')
  cfg=get(database,'<Q');mode=get(source+0x30,'<I');feedback=get(0xC2E080,'<Q');guard=get(0xC2E078,'<Q');vendor=get(get(obj+0x34F8,'<Q')+0x144,'<B');table=bytes(r.uc.mem_read(0x2A3798,49*8))
  counts['manager_window_prepare']+=1
  result=ask(worker,dict(manager=bytes(r.uc.mem_read(obj,0x3510)).hex(),feedback=bytes(r.uc.mem_read(feedback,0x350)).hex(),source=bytes(r.uc.mem_read(source,0x1352)).hex(),initialized=bool(get(guard,'<B')&1),feedback_address=feedback,vendor=vendor,table=[list(table[i:i+8]) for i in range(0,len(table),8)],unsigned=get(cfg+0xCD0,'<B'),relative=get(get(0xC2E410,'<Q')+mode*2,'<H') if mode<17 else 0))
  if 'error' in result:raise ValueError(result['error'])
  state=result['ok'];r.uc.mem_write(obj,bytes.fromhex(state['manager']));r.uc.mem_write(feedback,bytes.fromhex(state['feedback']));r.uc.mem_write(source,bytes.fromhex(state['source']))
  # An already-initialized guard retains its original byte representation.
  if not get(guard,'<B')&1 and state['initialized']:r.write(guard,'<B',1)
  if state['error'] is not None:raise ValueError(state['error'])
 original_tracking=reference_pen_manager_tracking_hook.run_manager_tracking
 def tracking(r,address,args):
  if address!=0x36560C:return original_tracking(r,address,args)
  obj,source,enabled=args[:3];counts['manager_window_tracking']+=1
  result=ask(worker,dict(op='tracking',manager=bytes(r.uc.mem_read(obj,0x3510)).hex(),source=bytes(r.uc.mem_read(source,32)).hex(),enabled=bool(enabled&1)))
  if 'error' in result:raise ValueError(result['error'])
  r.uc.mem_write(obj,bytes.fromhex(result['ok']))
 return [(original,prepare),(original_tracking,tracking)]

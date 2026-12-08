"""Offline manager identity marshalling to owned native snapshots."""
def replacements(ask,worker,counts):
 import reference_pen_manager_identity_hook
 original=reference_pen_manager_identity_hook.run_identity
 def identity(runtime,address,args):
  operations={0x6876A0:'local',0x687964:'cycle',0x69C2D4:'reset',0x69C134:'lookup',0x69C2E4:'filter',0x367218:'update',0x361D64:'finalize'}
  if address not in operations:
   counts['identity_scalar_fallback']+=1
   return original(runtime,address,args)
  op=operations[address];manager=args[0] if op in ('update','finalize') else None
  history=runtime.read(manager+0x34F8,'<Q')[0] if manager is not None else args[0]-(0x2C if op in ('reset','lookup','filter') else 0)
  action=dict(op=op)
  if op in ('cycle','local','lookup','filter','update'):action['value']=args[1]&(255 if op in ('local','lookup') else 0xffffffff)
  if op=='filter':action['pending']=bool(args[2]&1)
  counts['identity_'+op]+=1
  r=ask(worker,dict(manager=(bytes(runtime.uc.mem_read(manager,0x3510)) if manager is not None else bytes(0x3510)).hex(),history=bytes(runtime.uc.mem_read(history,0x170)).hex(),actions=[action]))
  if 'error' in r:raise ValueError(r['error'])
  state=r['ok'][0]
  if manager is not None:runtime.uc.mem_write(manager,bytes.fromhex(state['manager']))
  runtime.uc.mem_write(history,bytes.fromhex(state['history']))
  if state['error'] is not None:raise ValueError(state['error'])
  return state['result']
 return [(original,identity)]

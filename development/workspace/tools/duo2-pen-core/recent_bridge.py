"""Offline recent-cache ownership and ordered provider-event negotiation."""
def replacements(ask,worker,counts):
 import reference_pen_recent_history_hook
 original=reference_pen_recent_history_hook.run_recent
 def recent(r,address,args):
  get=lambda p,fmt:r.read(p,fmt)[0]
  obj=args[0]
  if address==0x687684:
   identity=args[1]&0xffffffff;r.write(obj+0x28,'<B',int(identity!=0))
   if not identity:return
   return recent(r,0x69B190,[obj+0x2C,identity,args[2]])
  if address==0x64B42C:action=dict(op='vendor',identity=args[0]&0xffffffff);data=bytes(0x11c)
  elif address==0x69B534:action=dict(op='kind',vendor=args[1]&255,kind=args[2]&65535);data=bytes(r.uc.mem_read(obj,0x11c))
  elif address==0x69B400:action=dict(op='assign',enable=bool(args[1]&1));data=bytes(r.uc.mem_read(obj,0x11c))
  elif address==0x69B190:action=dict(op='update',identity=args[1]&0xffffffff,protocol=args[2]&0xffffffff);data=bytes(r.uc.mem_read(obj,0x11c))
  else:raise ValueError('unsupported recent-pen history entry')
  counts['recent_'+action['op']]+=1
  table=bytes(r.uc.mem_read(0x2A3798,49*8));guard=get(0xC2E988,'<Q');initial=bool(get(guard,'<B'));events=[]
  q=dict(data=data.hex(),table=[list(table[i:i+8]) for i in range(0,len(table),8)],initialized=initial,random_allowed=all(k in r.callbacks for k in ('rand','srand')),action=action,events=events)
  for _ in range(16):
   counts['recent_requests']+=1;reply=ask(worker,q)
   if 'need' not in reply:break
   need=reply['need'];kind=need['kind']
   if kind=='time':
    if 'time' not in r.callbacks:raise ValueError('recent pen history requires an explicit clock')
    events.append(dict(kind='time',value=r.callbacks['time'](0)))
   elif kind=='seed':r.callbacks['srand'](need['seed']);events.append(dict(kind='seed',seed=need['seed']))
   elif kind=='random':
    value=r.callbacks['rand']()&0xffffffff
    if value>=0x80000000:value-=0x100000000
    events.append(dict(kind='random',value=value))
   else:raise ValueError('unknown native recent provider request')
  else:raise ValueError('recent provider request limit')
  if 'error' in reply:raise ValueError(reply['error'])
  state=reply['ok']
  if action['op']!='vendor':r.uc.mem_write(obj,bytes.fromhex(state['data']))
  if not initial and state['initialized']:r.write(guard,'<B',1)
  if state['error'] is not None:raise ValueError(state['error'])
  if action['op']=='vendor':r.write(args[1],'<H',state['result'][0]);r.write(args[2],'<B',state['result'][1])
 return [(original,recent)]

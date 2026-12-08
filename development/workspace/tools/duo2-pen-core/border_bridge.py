"""Offline border graph marshaling; native code owns prediction and free-list edits."""
def replacements(ask,worker,counts):
 import reference_pen_border_flow_hook
 def run(r,obj,head,acquisition,bounds):
  buffers,config,first,second=r.read(obj,'<4Q');free_head=r.read(buffers+0xc80,'<Q')[0];nodes={};todo=[head,first,second,free_head]
  while todo:
   token=todo.pop()
   if not token or token in nodes:continue
   if len(nodes)>=4096:raise ValueError('Unbounded border graph')
   data=bytes(r.uc.mem_read(token,0xc8));following=r.read(token+0x18,'<Q')[0];nodes[token]=dict(id=token,data=data.hex(),next=following);todo.append(following)
  counts['border_update']+=1
  q=dict(data=bytes(r.uc.mem_read(obj,0x110)).hex(),config=bytes(r.uc.mem_read(config,0x20)).hex(),first=first,second=second,nodes=list(nodes.values()),free_head=free_head,allocation_failures=r.read(buffers+0xc88,'<I')[0],head=head,acquisition=acquisition,bounds=r.read(bounds,'<4i'))
  response=ask(worker,q)
  if 'error' in response:raise ValueError('Rust border rejected input: '+str(response))
  s=response['ok']
  if 'error' in s['result']:raise ValueError('Rust border rejected graph/state')
  r.uc.mem_write(obj,bytes.fromhex(s['data']))
  for n in s['nodes']:r.uc.mem_write(n['id'],bytes.fromhex(n['data']))
  r.write(buffers+0xc80,'<Q',s['free_head']);r.write(buffers+0xc88,'<I',s['allocation_failures']);return s['result']['ok']
 return [(reference_pen_border_flow_hook.run_border,run)]

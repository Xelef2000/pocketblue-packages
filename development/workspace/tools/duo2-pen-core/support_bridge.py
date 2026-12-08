"""Offline suspension, antenna selection and border-history replacements."""
import struct

def replacements(ask,worker,counts):
 import pen_suspension,pen_border,reference_pen_border_history_hook
 def request(q):
  counts['support_'+q['op']]+=1;r=ask(worker,q)
  if 'error' in r:raise ValueError('Rust support rejected input')
  return r['ok']
 def antenna(axis,antenna,margin,regions,stitched_axis,antenna_regions,flip_axes=(0,0),swap_axes=0):
  near,border=request(dict(op='antenna',axis=axis,antenna=antenna,margin=margin,regions=regions,stitched=stitched_axis,lookup=list(antenna_regions),flip=flip_axes,swap=swap_axes));return near,border
 class Suspension:
  def __init__(self,pending=()):self.pending=list(pending)
  def update(self,incoming):
   incoming=list(incoming);objects=[];ids={}
   def index(v):
    if id(v) not in ids:ids[id(v)]=len(objects);objects.append(v)
    return ids[id(v)]
   pending=list(map(index,self.pending));arriving=list(map(index,incoming));r=request(dict(op='suspension',pending=pending,incoming=arriving,reports=[[v.window,v.category] for v in objects]))
   for v,(window,category) in zip(objects,r['reports']):v.window=window;v.category=category
   self.pending=[objects[i] for i in r['pending']]
   if 'error' in r['result']:raise ValueError('Rust suspension rejected graph')
   out,first=r['result']['ok'];return [objects[i] for i in out],None if first is None else objects[first]
 def history(r,address,args,fp):
  obj=args[0];read=lambda p,n:bytes(r.uc.mem_read(p,n)).hex();defaults=read(0x12a678,8)
  if address==0x69ce60:a=dict(op='reset',defaults=defaults)
  elif address==0x69ce7c:a=dict(op='trigger',source=read(args[1],0x408),output=read(args[2],0x128),criterion=args[3]&0xffffffff,ring=args[4],enabled=args[5])
  elif address==0x69cf1c:a=dict(op='handle',output=read(args[1],0x128),auxiliary=read(args[2],0xe78),scenario=read(args[3],8),kind=args[4]&0xffffffff,categories=r.read(0x2a3a14,'<3I'))
  elif address==0x69cf78:a=dict(op='update',values=struct.pack('<4Q',*fp).hex())
  elif address==0x69cfd0:a=dict(op='position',auxiliary=read(args[1],0xe78),kind=args[2]&0xffffffff,defaults=defaults)
  elif address==0x69d264:a=dict(op='history',kind=args[1]&0xffffffff)
  else:raise ValueError('Unknown history operation')
  state=request(dict(op='history',data=read(obj,0x30),actions=[a]))[0];v=state['result'];result=returned=None
  if a['op']=='handle':
   if v['error']:raise ValueError('Rust border history rejected kind')
   for ptr,key in [(args[1],'output'),(args[2],'auxiliary'),(args[3],'scenario')]:r.uc.mem_write(ptr,bytes.fromhex(v[key]))
  elif a['op']=='trigger':result=v
  elif a['op']=='history':returned=struct.unpack('<4Q',bytes.fromhex(v))
  r.uc.mem_write(obj,bytes.fromhex(state['data']));return result,returned
 return [(pen_border.antenna_near_border,antenna),(pen_suspension.SuspensionManager,Suspension),(reference_pen_border_history_hook.run_border_history,history)]

"""Offline calibration extraction for native magnitude thresholds/compensation."""
def replacements(ask,worker,counts):
 import reference_pen_mag_compensation_hook as ref
 import reference_pen_mag_helpers_hook as helpers
 import reference_pen_mag_free_hook as free_hook
 import reference_pen_mag_blocked_hook as blocked_hook
 def send(q):
  counts['magnitude_'+q['op']]+=1;result=ask(worker,q)
  if 'error' in result:raise ValueError(result['error'])
  return result['ok']
 def threshold(r,obj,source,window,axis):
  get=lambda p,f:r.read(p,f)[0]
  cfg=get(obj+8,'<Q');top=get(obj,'<Q');count=get(top+0x20,'<I')
  if count>3 or axis not in (0,1) or window&255>=16:raise ValueError('unbounded magnitude threshold topology')
  regions=get(top+8,'<Q') if count else 0
  return send(dict(op='threshold',raw=bytes(r.uc.mem_read(get(source,'<Q'),0x600)).hex(),window=window&255,axis=axis,regions=[list(r.read(regions+i*8+4,'<4B')) for i in range(count)],selected=get(top+0x44,'<I') if count else 0,gain=get(cfg+600,'<I'),base=get(cfg+get(source+0x48,'<B')*8+axis*4+0x240,'<I')))
 def compensation(r,obj,source,out,axis,antenna,which,ring,local):
  get=lambda p,f:r.read(p,f)[0];axis&=255;antenna&=255;which&=255
  if axis>=2 or which>=2:raise ValueError('invalid magnitude compensation axis/bin')
  mode=get(source+0x41,'<B');refresh=mode<3 and get(obj+0xE0,'<B')!=mode
  tables=[[],[]];shift=0;jnr=bytes(48);raw=bytes(0x600)
  if refresh:
   shift=get(0x2A3A01+mode,'<B');jnr=bytes(r.uc.mem_read(get(source+0x50,'<Q'),48));raw=bytes(r.uc.mem_read(get(source,'<Q'),0x600));selection=get(obj+0x10,'<Q')+mode*0x58
   for k,(countoff,entryoff) in enumerate(((0x48,0x4C),(0x50,0x54))):
    count=get(selection+countoff,'<I')
    tables[k]=[list(r.read(selection+entryoff+i*2,'<2B')) for i in range(count)] if count<=255 else [[0,0]]*256
  sigma=ref.run_mag_helper(r,0x690AC0,[obj,source,ring,which,axis])
  free=not get(get(source+0x28+axis*8,'<Q')+antenna+6,'<B')
  powers=[0,0];limit=0;multiplier=0
  if local&1:
   indices=r.read(0x2A36E0+which*2,'<2B');ptr=get(source+0x18,'<Q')+axis*0x40;powers=[get(ptr+i*4,'<I') for i in indices]
   ptr=get(obj+0x18,'<Q')+get(source+0x48,'<B')*0x30+((ring^1)&1)*0x18+(4 if mode==0 else 0x14)+(0xA8 if axis==1 else 0xC)
   limit=get(ptr,'<I');multiplier=get(get(obj+8,'<Q')+0x260,'<B')
  state=send(dict(op='compensate',data=bytes(r.uc.mem_read(obj,0x5B7)).hex(),out=get(out,'<I'),mode=mode,axis=axis,antenna=antenna,which=which,local=bool(local&1),shift=shift,selections=tables,jnr=jnr.hex(),raw=raw.hex(),sigma=sigma,free=free,powers=powers,jnr_threshold=limit,local_multiplier=multiplier))
  r.uc.mem_write(obj,bytes.fromhex(state['data']));r.write(out,'<I',state['out'])
  if state['error'] is not None:raise ValueError(state['error'])
  return state['value']
 original_helper=helpers.run_mag_helper
 def helper(r,address,args):
  get=lambda p,f:r.read(p,f)[0];obj=args[0]
  if address==0x68E92C:
   result=send(dict(op='attributes',bit=args[1]&255,mode=args[2]&0xffffffff));r.write(args[3],'<B',int(result[0]));r.write(args[4],'<B',int(result[1]));return
  if address==0x690B08:
   real,imag,maximum,antenna,data,which,index=args[1:8];which&=255;index&=255
   if which>=2 or index>=9:raise ValueError('invalid bit-data window')
   raw,powers=r.read(data+which*16,'<2Q')
   state=send(dict(op='accumulate',real=get(real,'<I'),imag=get(imag,'<I'),maximum=get(maximum,'<I'),antenna=get(antenna,'<B'),raw=bytes(r.uc.mem_read(raw,48)).hex(),powers=list(r.read(powers,'<9I')),which=which,index=index))
   for ptr,key in ((real,'real'),(imag,'imag'),(maximum,'maximum')):r.write(ptr,'<I',state[key])
   r.write(antenna,'<B',state['antenna'])
   if state['error']:raise ValueError(state['error'])
   return
  if address not in (0x68EA4C,0x68EBA8):return original_helper(r,address,args)
  source,bit,lookup,ring=args[1:5];mode=get(source+0x41,'<B');indices=r.read(lookup+(bit&255)*12+4,'<2B');selected=0 if ring&1 else 2
  cfg=get(obj+8,'<Q')+get(source+0x48,'<B')*0x30+mode*8
  sigmas=[[get(cfg+(0x1A0 if axis else 0x104)+(selected+j)*2,'<H') for j in range(2)] for axis in range(2)]
  q=dict(data=bytes(r.uc.mem_read(obj,0x5B7)).hex(),sigma=sigmas)
  if address==0x68EA4C:
   shift=helpers.slice_offset(mode);noise=get(source+0x38,'<Q');q.update(op='noise',noise=[[get(noise+axis*0x20+((index+shift)&255)*2,'<H') for index in indices] for axis in range(2)])
  else:
   if max(indices)>=16:raise ValueError('local-of-interest DFT outside recorded window')
   raw=get(source,'<Q');free=[not get(get(source+0x28+axis*8,'<Q')+get(raw+indices[0]*0x30+(0x2C if axis else 0x32C),'<b')+10,'<B') for axis in range(2)]
   powers=[[get(obj+index*0x48+(0x158 if axis else 0x134),'<I') for index in indices] for axis in range(2)];q.update(op='local',free=free,powers=powers)
  state=send(q);r.uc.mem_write(obj,bytes.fromhex(state['data']))
 def windows(r,obj,source,lookup,bit,axis):
  get=lambda p,f:r.read(p,f)[0];result=[]
  for index in r.read(lookup+(bit&255)*12+4,'<2B'):
   if index==255:result.append(dict(index=index,raw=bytes(48).hex(),powers=[0]*10,blocked=[False]*10));continue
   if index>=16:raise ValueError('magnitude DFT outside recorded window')
   ptr=get(source,'<Q')+index*0x30+(0x300 if axis==0 else 0);raw=bytes(r.uc.mem_read(ptr,48));start=get(ptr+44,'<b');flags=get(source+0x28+axis*8,'<Q')
   result.append(dict(index=index,raw=raw.hex(),powers=list(r.read(obj+index*0x48+(0x124 if axis==0 else 0x148),'<10I')),blocked=[bool(get(flags+start+i+6,'<B')) for i in range(10)]))
  return result
 def search_free(r,obj,source,out,bit,state,lookup,axis,ring):
  axis&=255
  if axis>=2:return 0
  get=lambda p,f:r.read(p,f)[0];bounds=get(source+8,'<Q')
  result=send(dict(op='search_free',data=bytes(r.uc.mem_read(obj,0x5B7)).hex(),work=bytes(r.uc.mem_read(out,12)).hex(),state=get(state,'<I'),axis=axis,windows=[windows(r,obj,source,lookup,bit,a) for a in range(2)],sigma=[free_hook.sigma_pair(r,obj,source,a,ring) for a in range(2)],bounds=[list(r.read(bounds+a*2,'<2B')) for a in range(2)]))
  r.uc.mem_write(out,bytes.fromhex(result['work']));r.write(state,'<I',result['state'])
  if result['error'] is not None:raise ValueError(result['error'])
  return result['value']
 def process_free(r,obj,source,work,bit,lookup,axis,primary,ring,retain,blocked=False):
  axis&=255
  if axis>=2:raise ValueError('invalid blocked axis' if blocked else 'invalid free-axis decision')
  get=lambda p,f:r.read(p,f)[0];selected=windows(r,obj,source,lookup,bit,axis);sigma=free_hook.sigma_pair(r,obj,source,axis,ring);cfg=get(obj+8,'<Q');mode=get(source+0x41,'<B');minimum=0
  if all(w['index']!=255 for w in selected) and mode in (1,2) and ring&1 and get(work+9,'<B')==1:
   offset=(get(work,'<B')-bytes.fromhex(selected[1]['raw'])[44])&255
   if offset<9:
    powers=[w['powers'][offset] for w in selected]
    if (not blocked and primary&1) or not all(p<get(obj+(0x5AE if blocked else 0x5B4),'<B')*2*s for p,s in zip(powers,sigma)):
     minimum=threshold(r,obj,source,get(work+8,'<B'),axis)
  return send(dict(op='process_blocked' if blocked else 'process_free',data=bytes(r.uc.mem_read(obj,0x5B7)).hex(),work=bytes(r.uc.mem_read(work,24 if blocked else 12)).hex(),windows=selected,sigma=sigma,axis=axis,primary=bool(primary&1),ring=bool(ring&1),retain=bool(retain&1),mode=mode,minimum=minimum,minimum_multiplier=get(cfg+0x25C,'<B'),radius=get(cfg+(0x25E if ring&1 else 0x25F),'<B')))
 def process_blocked(r,obj,source,work,bit,lookup,ring):
  return process_free(r,obj,source,work,bit,lookup,r.read(work+4,'<I')[0]&255,0,ring,0,True)
 def search_blocked(r,scratch,obj,source,out,bit,state,lookup,noise_enabled,ring):
  get=lambda p,f:r.read(p,f)[0];mode=get(source+0x41,'<B');indices=list(r.read(lookup+(bit&255)*12+4,'<2B'))
  if 255 in indices:return 0
  if max(indices)>=16:raise ValueError('blocked candidate outside DFT window')
  shifted=[(i+helpers.slice_offset(mode))&255 for i in indices]
  if max(shifted)>=16:raise ValueError('blocked candidate outside correlation table')
  raw=get(source,'<Q');powers=get(source+0x18,'<Q');noise=get(source+0x38,'<Q');events=[]
  q=dict(op='search_blocked',data=bytes(r.uc.mem_read(obj,0x5B7)).hex(),work=bytes(r.uc.mem_read(out,24)).hex(),state=get(state,'<I'),scratch=get(scratch,'<I'),mode=mode,indices=indices,masks=list(r.read(get(source+0x50,'<Q')+0x34,'<2I')),noise_enabled=bool(noise_enabled&1),sigma=[free_hook.sigma_pair(r,obj,source,a,ring) for a in range(2)],powers=[[get(powers+a*0x40+i*4,'<I') for i in shifted] for a in range(2)],noise=[[get(noise+a*0x20+i*2,'<H') for i in shifted] for a in range(2)],starts=[[get(raw+i*0x30+(0x300 if a==0 else 0)+0x2C,'<B') for i in indices] for a in range(2)],peaks=[[get(raw+i*0x30+(0x300 if a==0 else 0)+0x2E,'<B') for i in indices] for a in range(2)],events=events)
  counts['magnitude_search_blocked']+=1
  for _ in range(9):
   counts['magnitude_blocked_requests']+=1;reply=ask(worker,q)
   if 'need' not in reply:break
   need=reply['need'];request=need['request'];r.uc.mem_write(obj,bytes.fromhex(need['data']));r.write(scratch,'<I',need['out']);code=None;error=None
   try:code=compensation(r,obj,source,scratch,request['axis'],request['antenna'],request['which'],ring,int(request['local']))
   except ValueError as e:error=str(e)
   events.append(dict(request=request,input=need['out'],data=bytes(r.uc.mem_read(obj,0x5B7)).hex(),out=get(scratch,'<I'),code=code,error=error))
  else:raise ValueError('blocked compensation provider limit')
  if 'error' in reply:raise ValueError(reply['error'])
  result=reply['ok'];r.uc.mem_write(obj,bytes.fromhex(result['data']));r.uc.mem_write(out,bytes.fromhex(result['work']));r.write(state,'<I',result['state']);r.write(scratch,'<I',result['scratch'])
  if result['error'] is not None:raise ValueError(result['error'])
  return result['value']
 return [(ref.threshold,threshold),(ref.compensation,compensation),(original_helper,helper),(free_hook.search_free,search_free),(free_hook.process_free,process_free),(blocked_hook.search_blocked,search_blocked),(blocked_hook.process_blocked,process_blocked)]

"""Offline extraction for native bounded signal cleaning."""
def replacements(ask,worker,counts):
 import reference_pen_signal_clean_hook as ref
 def run(r,address,obj,source,aux,axis,transmitter,center,radius,background=0):
  get=lambda p,f:r.read(p,f)[0]
  bounds=[[0,0],[0,0]];regions=[];lookup=[];stitched=False;selector=0
  if axis in (0,1) and transmitter in (0,1):
   selector=get(source+0x2b1+transmitter*2+axis,'<B')
   if address==0x67dce4 and selector<16:
    table=get(obj+0x248,'<Q');bounds=[list(r.read(table+4+a*2,'<2B')) for a in range(2)];stitched=get(obj+0x254,'<I')==1
    antenna=((center&255)+get(aux+selector*0x30+(0x300 if axis==0 else 0)+0x2e,'<B')-4)&255
    if axis==1 and stitched and bounds[1][1]<antenna and get(obj+0x240,'<I')>1:
     count=get(obj+0x240,'<I')
     if count>32:raise ValueError('Unbounded cleaning region count')
     regions=[list(r.read(table+i*8+6,'<2B')) for i in range(count)]
     length=get(get(0xc2e258,'<Q')+2,'<H')
     if length>256:raise ValueError('Unbounded cleaning lookup')
     lookup=list(r.uc.mem_read(get(get(0xc2e970,'<Q')+8,'<Q'),length)) if length else []
  counts['signal_clean']+=1
  reply=ask(worker,dict(aux=bytes(r.uc.mem_read(aux,0xe78)).hex(),axis=axis,transmitter=transmitter,selector=selector,center=center&255,radius=radius&255,background=background,auxiliary=address==0x67dce4,bounds=bounds,regions=regions,antenna_regions=lookup,stitched=stitched))
  if 'error' in reply:raise ValueError(reply['error'])
  result=reply['ok'];r.uc.mem_write(aux,bytes.fromhex(result['aux']))
  if result['error'] is not None:raise ValueError(result['error'])
  return result['value']
 import reference_pen_clean_flow_hook as flow_ref
 def flow(r,obj,source,aux,peaks,enabled):
  get=lambda p,f:r.read(p,f)[0]
  table=get(obj+0x248,'<Q');count=get(obj+0x240,'<I')
  if not 1<=count<=32:raise ValueError('Unverified border region count')
  bounds=[list(r.read(table+4+a*2,'<2B')) for a in range(2)]
  regions=[list(r.read(table+i*8+6,'<2B')) for i in range(count)]
  stitched=get(obj+0x254,'<I')==1;lookup=[]
  if stitched and count>1:
   length=get(get(0xc2e258,'<Q')+2,'<H')
   if length>256:raise ValueError('Unbounded cleaning lookup')
   lookup=list(r.uc.mem_read(get(get(0xc2e970,'<Q')+8,'<Q'),length)) if length else []
  counts['clean_flow']+=1
  reply=ask(worker,dict(op='flow',aux=bytes(r.uc.mem_read(aux,0xe78)).hex(),source=bytes(r.uc.mem_read(source,0x2b5)).hex(),peaks=list(r.read(peaks,'<2B')),enabled=list(r.read(enabled,'<2B')),bounds=bounds,regions=regions,antenna_regions=lookup,stitched=stitched,flip_axes=[bool(x) for x in r.read(obj+0xb6e,'<2B')],swap_axes=bool(get(obj+0xb70,'<B')),force_tip=bool(get(obj+0xd68,'<B')),ring=bool(get(obj+0xd2f,'<B'))))
  if 'error' in reply:raise ValueError(reply['error'])
  result=reply['ok'];r.uc.mem_write(aux,bytes.fromhex(result['aux']));r.write(enabled,'<2B',*result['enabled'])
  if result['error'] is not None:raise ValueError(result['error'])
  return result['value']
 return [(ref.run_signal_clean,run),(flow_ref.run_clean_flow,flow)]

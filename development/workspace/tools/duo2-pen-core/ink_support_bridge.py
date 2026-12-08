"""Offline bounded ink-support adapters; all processing runs in native helpers."""
def replacements(ask,worker,counts):
 import reference_pen_border_com_hook as border_ref
 import reference_pen_stitched_crop_hook as crop_ref
 import reference_pen_ring_centroids_flow_hook as ring_ref
 def request(r,obj,q):
  q['data']=bytes(r.uc.mem_read(obj,0xd70)).hex();counts['ink_'+q['op']]+=1;reply=ask(worker,q)
  if 'error' in reply:raise ValueError(reply['error'])
  result=reply['ok'];r.uc.mem_write(obj,bytes.fromhex(result['data']))
  if result.get('error') is not None:raise ValueError(result['error'])
  return result
 def border(r,obj,source,peak,other,axis):
  import struct
  get=lambda p,f:r.read(p,f)[0];table=get(obj+0x248,'<Q');vendor=get(obj+8,'<I');offset=0x908 if get(source+0x2b9,'<B') else 0x848+min(vendor,3)*48
  coefficients=[]
  for i in range(6):
   pointer=get(obj+offset+i*8,'<Q');coefficients.append(list(r.read(pointer,'<2I')) if pointer else [0,0])
  mapping=[]
  for a in range(2):
   pointer=get(obj+0x838+a*8,'<Q');mapping.append(list(r.uc.mem_read(pointer,12)) if pointer else [255]*12)
  result=request(r,obj,dict(op='border',source=bytes(r.uc.mem_read(source,0x2bd)).hex(),peak=peak&255,other=other&255,axis=axis&0xffffffff,bounds=[list(r.read(table+4+a*2,'<2B')) for a in range(2)],mapping=mapping,coefficients=coefficients,limit=get(0x25ec58,'<Q'),high_negative=get(0x280f70,'<Q'),low_clip=list(r.read(0x5df30,'<2Q')),thresholds=list(r.read(get(obj+0x10,'<Q')+0xc,'<2I'))))
  return struct.unpack('<d',struct.pack('<Q',result['value']))[0]
 def crop(r,obj,source,peaks,transmitter):
  get=lambda p,f:r.read(p,f)[0];table=get(obj+0x248,'<Q');count=get(obj+0x240,'<I');axis=get(obj+0x254,'<I');lookup=[]
  if count>32:raise ValueError('Unbounded crop topology')
  if axis==1 and count>1:
   length=get(get(0xc2e258,'<Q')+2,'<H')
   if length>256:raise ValueError('Unbounded crop lookup')
   lookup=list(r.uc.mem_read(get(get(0xc2e970,'<Q')+8,'<Q'),length)) if length else []
  request(r,obj,dict(op='crop',source=bytes(r.uc.mem_read(source,0x2bd)).hex(),raw=bytes(r.uc.mem_read(get(source+0x290,'<Q'),0x600)).hex(),peaks=list(r.read(peaks,'<2B')),transmitter=transmitter,axis=axis,roi=[list(r.read(get(source+0x298,'<Q')+a*2,'<2B')) for a in range(2)],bounds=[list(r.read(table+4+a*2,'<2B')) for a in range(2)],regions=[list(r.read(table+i*8+6,'<2B')) for i in range(count)],lookup=lookup))
 def ring(r,obj,primary,raw,alternate,cleaned,out,tip_delta,peak_delta,peaks,shifts,tip_centers,ring_centers,near,border):
  storage=primary==obj+0xa10
  if storage and (alternate,out,tip_delta,peak_delta,peaks,shifts)!=(obj+0xaa0,obj+0x9e0,obj+0x26e,obj+0x26a,obj+0x268,obj+0x26c):raise ValueError('Unsupported ring object layout')
  result=request(r,obj,dict(op='ring',powers=[list(r.read(raw+a*36,'<9I')) for a in range(2)],cleaned=[list(r.read(cleaned+a*36,'<9I')) for a in range(2)],tip_centers=list(r.read(tip_centers,'<2b')),ring_centers=list(r.read(ring_centers,'<2b')),near=bool(near&1),border=bool(border&1),object_storage=storage,out=list(r.read(out,'<2Q')),tip_delta=list(r.read(tip_delta,'<2B')),peak_delta=list(r.read(peak_delta,'<2B')),peaks=list(r.read(peaks,'<2B')),shifts=list(r.read(shifts,'<2b'))))
  for a in range(2):r.write(primary+a*72,'<9Q',*result['primary'][a]);r.write(alternate+a*72,'<9Q',*result['alternate'][a])
  r.write(out,'<2Q',*result['out'])
  for p,key,fmt in [(tip_delta,'tip_delta','<2B'),(peak_delta,'peak_delta','<2B'),(peaks,'peaks','<2B'),(shifts,'shifts','<2b')]:r.write(p,fmt,*result[key])
 return [(border_ref.run_border_com,border),(crop_ref.run_stitched_crop,crop),(ring_ref.run_ring_centroids_flow,ring)]

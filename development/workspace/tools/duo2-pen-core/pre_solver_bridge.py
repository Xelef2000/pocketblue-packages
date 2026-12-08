"""Offline bounded pre-solver topology/calibration adapter."""
def replacements(ask,worker,counts):
 import reference_pen_prels_hook as pre
 import reference_pen_phase_criteria_hook as phase_ref
 import reference_pen_signal_trend_hook as trend_ref
 def topology(r,obj):
  get=lambda p,f:r.read(p,f)[0];count=get(obj+0x240,'<I');table=get(obj+0x248,'<Q');stitched=get(obj+0x254,'<I')==1;lookup=[]
  if not 1<=count<=32:raise ValueError('Unbounded pre-solver topology')
  if stitched and count>1:
   length=get(get(0xc2e258,'<Q')+2,'<H')
   if length>256:raise ValueError('Unbounded pre-solver lookup')
   lookup=list(r.uc.mem_read(get(get(0xc2e970,'<Q')+8,'<Q'),length)) if length else []
  return dict(bounds=[list(r.read(table+4+a*2,'<2B')) for a in range(2)],regions=[list(r.read(table+i*8+6,'<2B')) for i in range(count)],lookup=lookup,topology_stitched=stitched)
 def invoke(r,obj,q,source=None):
  counts['pre_solver_'+q['op']]+=1
  q['data']=bytes(r.uc.mem_read(obj,0xd70)).hex()
  if source is not None:q['source']=bytes(r.uc.mem_read(source,0x2b8)).hex()
  reply=ask(worker,q)
  if 'error' in reply:raise ValueError(reply['error'])
  result=reply['ok'];r.uc.mem_write(obj,bytes.fromhex(result['data']))
  if source is not None:r.uc.mem_write(source,bytes.fromhex(result['source']))
  if result['error'] is not None:raise ValueError(result['error'])
  return result['value']
 def phase(r,obj,source,bins,axis,transmitter,peak,threshold,angle,flags):
  import struct
  selector=r.read(source+0x2b1+transmitter*2+axis,'<B')[0] if axis in (0,1) and transmitter in (0,1) else 0
  return invoke(r,obj,dict(op='phase',bins=list(bins),axis=axis,transmitter=transmitter,peak=peak&255,selector=selector,threshold=threshold,angle=struct.unpack('<I',struct.pack('<f',angle))[0],flags=[v&255 for v in flags],raw=bytes(r.uc.mem_read(r.read(source+0x290,'<Q')[0],0x600)).hex()))
 def trend(r,obj,axis,powers,peak,stitched,puc):
  cfg=r.read(obj+0x110,'<Q')[0]
  return invoke(r,obj,dict(op='trend',axis=axis,powers=list(r.read(powers,'<9I')),peak=peak&255,stitched=stitched&255,puc=bool(puc&1),threshold=r.read(cfg+0x97c,'<I')[0],**topology(r,obj)))
 def prepare(r,obj,source,op):
  get=lambda p,f:r.read(p,f)[0];mode=get(obj+0xf0,'<I');vendor=get(source+0x2b7,'<B');cfg=get(obj+0x110,'<Q');index=min(mode,255)*6+vendor*2
  return dict(op=op,raw=bytes(r.uc.mem_read(get(source+0x290,'<Q'),0x600)).hex(),profile=list(r.uc.mem_read(get(obj+0x10,'<Q'),0x106+index)),settings=list(r.uc.mem_read(cfg,max(0xb18,0x972+index))),**topology(r,obj))
 def axis(r,obj,axis,source,peak,stitched):
  q=prepare(r,obj,source,'axis');q.update(axis=axis,peak=peak&255,stitched=stitched&255);return invoke(r,obj,q,source)
 def outer(r,obj,source,peaks,stitched):
  q=prepare(r,obj,source,'prels');q.update(peaks=list(r.read(peaks,'<2B')),stitched=stitched&255);return invoke(r,obj,q,source)
 def ring(r,obj,source,tip,ring,peaks,deltas):
  cfg=r.read(obj+0x110,'<Q')[0]
  return invoke(r,obj,dict(op='ring',raw=bytes(r.uc.mem_read(r.read(source+0x290,'<Q')[0],0x600)).hex(),tip=list(r.read(tip,'<2Q')),ring=list(r.read(ring,'<2Q')),peaks=list(r.read(peaks,'<2B')),deltas=list(r.read(deltas,'<2b')),tolerance=r.read(obj+0x20,'<I')[0],threshold=r.read(cfg+0xb10,'<I')[0],angle=r.read(cfg+0xb14,'<I')[0]),source)
 return [(phase_ref.run_phase_criteria,phase),(trend_ref.run_signal_trend,trend),(pre.per_axis,axis),(pre.run_prels,outer),(pre.ring_validation,ring)]
